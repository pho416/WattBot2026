"""Assemble an already-retrieved CP request offline from a JSON input file.

This command is NOT an end-to-end retrieval or inference runner. It has no
network or API-dispatch capability. See assembly.assemble_cp for inputs.
"""
import argparse
import json
from pathlib import Path
from repro.cp_runtime.assembly import assemble_cp


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('output already exists; refusing overwrite')
    data = json.loads(args.input.read_text(encoding='utf-8'))
    request, receipt = assemble_cp(data['base_request'], qid=data['question_id'],
        question=data['question'], answer_unit=data['answer_unit'],
        visible_node_ids=data['visible_node_ids'], visual_record=data['visual_record'])
    with args.output.open('x', encoding='utf-8') as f:
        json.dump({'request': request, 'receipt': receipt}, f, ensure_ascii=False, indent=2)
        f.write('\n')


if __name__ == '__main__':
    main()
