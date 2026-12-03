"""Targeted permitted-development original PDF/table inspection; no inference."""
import csv
from decimal import Decimal
import importlib.util
import json
from pathlib import Path

import fitz
from wattbot.common import file_hash
from wattbot.scientific_run import read
from wattbot.storage import save

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent


def main():
    split=read(ROOT/'data/splits/retrieval_seed2026.json')
    lock=read(ROOT/'outputs/research/LOCKED_DEV_EVAL_MANIFEST.json')
    assert 'q222' in set(split['development'])-set(lock['question_ids']) and 'q222' not in split['validation']
    with (ROOT/'data/raw/train_QA.csv').open(encoding='utf-8-sig',newline='') as stream:
        gold=next(row for row in csv.DictReader(stream) if row['id']=='q222')
    metadata={item['doc_id']:item for item in read(ROOT/'data/processed/parse_manifest.json')['documents'] if item['status']=='ok'}
    extracts=[]
    for doc_id,pages in [('gao2025',[21,22]),('luccioni2025c',[11,12])]:
        path=ROOT/'data/papers'/f'{doc_id}.pdf'
        assert file_hash(path)==metadata[doc_id]['source_sha256']
        with fitz.open(path) as document:
            for page in pages:
                extracts.append({'doc_id':doc_id,'pdf_page':page,'source_sha256':file_hash(path),
                    'original_pdf_text':document[page-1].get_text(sort=True),
                    'method':'PyMuPDF text extraction for source review; not substitute native offsets'})
    spec=importlib.util.spec_from_file_location('q222_native_source_reader',ROOT/'outputs/research/round2_repository_gap_check/check_offline.py')
    probe=importlib.util.module_from_spec(spec);spec.loader.exec_module(probe)
    import asyncio
    store=probe.ReadOnlyNativeRecords(Path(read(ROOT/'outputs/submission/trial_01/protocol.json')['index'])/'native.db')
    nodes=[]
    for identifier in ['gao2025:sec21:p44','luccioni2025c:sec11:p12']:
        node=asyncio.run(store.get_node(identifier))
        nodes.append({'id':node.node_id,'doc_id':node.metadata['document_id'],'page':node.metadata.get('page'),
            'source_sha256':node.metadata.get('source_sha256'),'original_native_text':node.text})
    store.connection.close()
    save(OUT/'Q222_SOURCE_RECEIPTS.json',{'permitted_exposed_development_only':True,'gold_row':gold,
        'pdf_extracts':extracts,'native_nodes':nodes,
        'oracle_decimal_ratio':str(Decimal('1247.61')/Decimal('50.5')),
        'oracle_is_not_deployable_measurement':True})
    for item in extracts:
        print('\n===',item['doc_id'],'PDF page',item['pdf_page'],'===\n'+item['original_pdf_text'],flush=True)


if __name__=='__main__':main()
