"""Read original source pages and test a declared analyst proof offline."""
from dataclasses import asdict
from decimal import Decimal
import json
from pathlib import Path
import sys
import traceback
import pymupdf

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from wattbot.common import file_hash
from wattbot.contracts import EvidencePacket, Question, SourceSpan
from wattbot.corpus.store import Corpus
from wattbot.retrieval.source_selection import evaluate_source_bound
from wattbot.grounding.operand_verification import verify_operand_bindings

OUT = ROOT / 'outputs/research/semantic_evidence_program/step6/diagnosis_20261118'


def main():
    corpus = Corpus.load(ROOT)
    sources = []
    for doc_id in ('gao2025', 'dodge2022'):
        path = ROOT / 'data/papers' / (doc_id + '.pdf')
        sha = file_hash(path)
        assert sha == corpus.documents[doc_id]['source_sha256']
        with pymupdf.open(path) as document:
            for page in document:
                text = page.get_text()
                relevant = 'gemma' in text.casefold() if doc_id == 'gao2025' else '6.1' in text
                if relevant:
                    item = {'doc_id': doc_id, 'pdf_page': page.number + 1, 'pdf_sha256': sha, 'text': text}
                    sources.append(item)
                    page.get_pixmap(matrix=pymupdf.Matrix(1.5, 1.5)).save(OUT / (doc_id + '_page_' + str(page.number + 1) + '.png'))
                    lines = text.splitlines()
                    indexes = set()
                    for i, line in enumerate(lines):
                        if any(term in line.casefold() for term in ('gemma', 'bloom', '6.1', '50.5', '1,247')):
                            indexes.update(range(max(0, i - 3), min(len(lines), i + 5)))
                    print(json.dumps({'doc_id': doc_id, 'page': page.number + 1,
                        'excerpts': [{'line': i+1, 'text': lines[i]} for i in sorted(indexes)]}, indent=2))
    (OUT / 'ORIGINAL_PDF_SOURCE_EVIDENCE.json').write_text(json.dumps(sources, indent=2), encoding='utf-8')
    prompt = json.loads((OUT / 'prompt_0008.json').read_text())
    saved = next(s for s in prompt['original_sources'] if s['id'] == 'kohaku:dodge2022:sec7:p7')
    text = ''.join(line['text'] for line in saved['lines'])
    packet = EvidencePacket(saved['id'], saved['doc_id'], saved['id'][7:], saved['page'],
        corpus.documents[saved['doc_id']]['source_sha256'], text, [SourceSpan(0, len(text), text)],
        source_kind=saved['source_kind'])
    question = Question.from_dict(prompt['question'])
    raw = {'status': 'answer', 'answer_type': 'scalar', 'facts': [
        {'id': 'parameters', 'evidence_id': packet.id, 'lines': [17, 18],
         'value': '6.1', 'unit': 'billion parameters',
         'scope_rationale': 'The original cloud carbon-intensity study reports training this large language model.'}],
        'expression': {'fact': 'parameters'}, 'explanation': 'Directly quoted model size, with original billion magnitude.'}
    receipt = {'analyst_constructed_not_a_model_response': True, 'packet': asdict(packet), 'raw': raw,
               'comparison': 'Diagnostic only; no alteration of frozen model output or submission.',
               'q222_expected_arithmetic': str(Decimal('1247.61') / Decimal('50.5'))}
    try:
        proof = evaluate_source_bound(ROOT, raw, question, [packet])
        receipt['source_proof'] = proof
        receipt['operand_assessment'] = verify_operand_bindings(question, proof, [packet])
        receipt['passed'] = True
    except Exception as error:
        receipt.update(passed=False, error_type=type(error).__name__, error=str(error), traceback=traceback.format_exc())
    (OUT / 'Q243_DIAGNOSTIC_SOURCE_PROOF.json').write_text(json.dumps(receipt, indent=2), encoding='utf-8')
    print(json.dumps({k: v for k, v in receipt.items() if k not in ('packet', 'source_proof', 'traceback')}, indent=2))


if __name__ == '__main__':
    main()
