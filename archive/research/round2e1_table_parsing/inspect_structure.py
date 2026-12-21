"""Read-only table fidelity diagnostics; not a production binding adapter."""
from dataclasses import asdict
import importlib.util
import json
from pathlib import Path
import re

import pymupdf

from wattbot.common import file_hash
from wattbot.pdf_tables import extract_table_packets


ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent


def structure_observations(packet):
    header = packet.table['header']['cells']
    return {
        'caption_fragments_in_header': any(re.search(r'\b(?:table\s+\d|models|training)\b', cell, re.I)
                                           for cell in header),
        'has_caption_binding': bool(packet.caption),
        'has_footnote_bindings': bool(packet.table.get('footnotes')),
        'faithful_cell_grid': packet.table['faithful_cell_grid'],
        'cell_geometry_retained': all(row.get('cell_bboxes') and row.get('cell_spans')
                                      for row in [packet.table['header'], *packet.table['rows']]),
        'semantic_binding_verified': False,
    }


def dump(name, value):
    (OUT / name).write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def main():
    baseline = json.loads((ROOT / 'outputs/research/post_submission_0843_audit/BASELINE_MANIFEST.json').read_text())
    before_path = OUT / 'BEFORE.json'
    if not before_path.exists():
        paths = [*ROOT.glob('wattbot/*.py'), ROOT / 'submission.csv', ROOT / 'Score.py',
                 ROOT / 'outputs/research/backbone_api_budget/global_budget.json',
                 ROOT / 'outputs/research/backbone_api_budget/allocations/submission_trial_01/global_budget.json',
                 ROOT / 'outputs/research/round2e_operand_verification/SOURCE_CHANGE_MANIFEST.json',
                 ROOT / 'outputs/research/round2d_operand_followup/VARIANT_TRACES.json']
        dump('BEFORE.json', {str(path.relative_to(ROOT)): file_hash(path) for path in paths})
    before = json.loads(before_path.read_text())
    assert all(file_hash(ROOT / path) == sha for path, sha in before.items())
    checkpoints = baseline['checkpoint_hashes']
    assert len(checkpoints) == 317
    assert all(file_hash(ROOT / 'outputs/submission/trial_01/questions' / (identifier + '.json')) == sha
               for identifier, sha in checkpoints.items())
    pinned = {path: file_hash(Path(path)) == sha for path, sha in baseline['source_index_dataset_hashes'].items()
              if '/data/' in path or path.endswith('/Score.py') or path.endswith('.db')}
    assert all(pinned.values())
    protocol = json.loads((ROOT / 'outputs/submission/trial_01/protocol.json').read_text())
    policy = json.loads(Path(protocol['policy']).read_text())
    flags = ['question_page_recovery', 'scope_operand_selection', 'operand_query_fallback', 'source_operand_verification']
    assert not any(policy.get(flag, False) for flag in flags)
    pdf = ROOT / 'data/papers/gao2025.pdf'
    sha = file_hash(pdf)
    receipt = json.loads((ROOT / 'outputs/research/round2c_evidence_chain_diagnosis/Q222_SOURCE_RECEIPTS.json').read_text())
    assert sha == next(item['source_sha256'] for item in receipt['pdf_extracts']
                       if item['doc_id'] == 'gao2025' and item['pdf_page'] == 21)
    tables = extract_table_packets(pdf, 'gao2025', 21, sha)
    dump('NATIVE_TABLE_PACKETS.json', [asdict(packet) for packet in tables])
    with pymupdf.open(pdf) as document:
        page = document[20]
        raw_lines = [{'bbox': line['bbox'], 'spans': line['spans']}
                     for block in page.get_text('dict')['blocks'] for line in block.get('lines', [])]
        dump('ORIGINAL_PAGE_LINES.json', {'doc_id': 'gao2025', 'page': 21, 'source_sha256': sha,
                                         'lines': raw_lines, 'association_status': 'RAW_UNBOUND_OBSERVATIONS'})
        strategy_results = []
        for strategy in ['lines', 'lines_strict', 'text']:
            finder = page.find_tables(strategy=strategy)
            strategy_results.append({'strategy': strategy, 'tables': [
                {'bbox': list(native.bbox), 'header_external': native.header.external,
                 'header_names': native.header.names, 'matrix': native.extract()}
                for native in finder.tables], 'scope_and_footnotes_verified': False})
        dump('TARGETED_EXTRACTION_COMPARISON.json', strategy_results)
    reviewed = {
        'TAGOP_numeric': ROOT.parent / 'research_upstream/TAT-QA/tatqa_utils.py',
        'TAGOP_cell_index': ROOT.parent / 'research_upstream/TAT-QA/tag_op/data/tatqa_dataset.py',
        'FinQA_row_binding': ROOT.parent / 'research_upstream/FinQA/code/utils/general_utils.py',
        'Docling_table_structure': ROOT.parent / 'ref_repos/docling/docling/models/stages/table_structure/table_structure_model.py',
    }
    dump('STRUCTURE_DECISION.json', {
        'decision': 'HOLD', 'representation_sufficient_for_verified_binding': False,
        'original_pdf_contains_recoverable_text': True, 'native_table_count': len(tables),
        'observations': [structure_observations(packet) for packet in tables],
        'pdfplumber_installed': importlib.util.find_spec('pdfplumber') is not None,
        'docling_runtime_executed': False, 'docling_recovery_of_gao_demonstrated': False,
        'reviewed_source_sha256': {name: file_hash(path) for name, path in reviewed.items()},
        'pymupdf_version': pymupdf.VersionBind,
        'native_detector_calls': 4, 'native_index_searches': 0, 'paid_requests': 0,
        'footnote_50_5a_numeric_semantic_acceptance': 'NOT_IMPLEMENTED_STRUCTURAL_GATE_FAILED',
        'production_files_changed': [], 'new_flag_added': False,
        'checkpoint_hashes_verified': len(checkpoints), 'pinned_hashes_verified': len(pinned),
        'all_production_source_and_ledgers_unchanged': True, 'experimental_flags_off': True,
    })
    dump('SOURCE_CHANGE_MANIFEST.json', {
        'decision': 'HOLD', 'production_functions_changed': [],
        'research_only_files': {str(path.relative_to(ROOT)): file_hash(path) for path in [
            Path(__file__).resolve(), ROOT / 'tests/test_table_structure_gate.py']},
        'all_preexisting_production_source_hashes_unchanged': True,
        'preserved_hashes': before, 'checkpoint_hashes_verified': len(checkpoints),
        'pinned_source_index_dataset_hashes_verified': len(pinned),
        'flags_remain_off': flags, 'paid_requests': 0, 'index_searches': 0,
        'new_native_detector_calls_per_diagnostic_run': 4,
        'numeric_parser_and_Decimal_unchanged': True,
        'footnote_interpretation_verified': False, 'both_operand_bindings_verified': False,
        'report_hashes': {path.name: file_hash(path) for path in OUT.glob('*.md')},
        'test_log': 'full_tests.log',
    })
    print('HOLD: table header/caption/footnote binding unavailable; preservation PASS (317 checkpoints).')


if __name__ == '__main__':
    main()
