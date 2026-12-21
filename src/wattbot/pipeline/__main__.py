"""Assemble an already-retrieved CP request offline from a JSON input file.

This command is NOT an end-to-end retrieval or inference runner. It has no
network or API-dispatch capability. See assembly.assemble_cp for inputs.
"""
import argparse
import json
from pathlib import Path
from wattbot.pipeline.assembly import assemble_cp
from wattbot.evidence.lineage import LineageRecorder


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--observe-final-evidence', action='store_true', help='Include default-off diagnostic metadata')
    args = parser.parse_args()
    if args.output.exists():
        parser.error('output already exists; refusing overwrite')
    data = json.loads(args.input.read_text(encoding='utf-8'))
    request, receipt = assemble_cp(data['base_request'], qid=data['question_id'],
        question=data['question'], answer_unit=data['answer_unit'],
        visible_node_ids=data['visible_node_ids'], visual_record=data['visual_record'],
        evidence_observer=LineageRecorder(observe_final_evidence=True) if args.observe_final_evidence else None)
    with args.output.open('x', encoding='utf-8') as f:
        json.dump({'request': request, 'receipt': receipt}, f, ensure_ascii=False, indent=2)
        f.write('\n')


if __name__ == '__main__':
    main()
