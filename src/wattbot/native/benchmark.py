"""Freeze question-only inputs before retrieval/predictions; labels stay out of inference."""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

from wattbot.common import digest, file_hash
from wattbot.storage import save
from wattbot.contracts import ContractError, Question

SEED="wattbot-core-v2-working-2026-v1"


def eligible(root: Path):
    split=json.loads((root/'data/splits/retrieval_seed2026.json').read_text(encoding='utf-8'))
    lock=json.loads((root/'outputs/research/LOCKED_DEV_EVAL_MANIFEST.json').read_text(encoding='utf-8'))
    dev=set(split['development'])
    blocked=set(lock['question_ids'])|set(lock['exclusions'])
    return dev-blocked,dev,blocked


def selected_inputs(root: Path, ids: list[str]):
    allowed,_,_=eligible(root)
    if not set(ids)<=allowed:
        raise ContractError('Reserved, known exposed or nondevelopment input requested')
    rows={}
    with (root/'data/raw/train_QA.csv').open(encoding='utf-8-sig',newline='') as f:
        for r in csv.DictReader(f):
            if r['id'] not in ids:
                continue  # never inspect question/label fields of other partitions
            q=Question.from_dict({k:r[k] for k in ('id','question','answer_unit')})
            if q.id in rows:
                raise ContractError('Duplicate question ID')
            rows[q.id]=q.__dict__
    if set(rows)!=set(ids):
        raise ContractError('Input IDs absent from question bank')
    return [rows[i] for i in ids]


def freeze(root: Path, out: Path, size=16):
    allowed,dev,blocked=eligible(root)
    if not 1<=size<=len(allowed):
        raise ContractError('Invalid benchmark size')
    ids=sorted(allowed,key=lambda i:hashlib.sha256((SEED+':'+i).encode()).hexdigest())[:size]
    # Freeze IDs before exporting any selected question text. Never overwrite.
    out.mkdir(parents=True,exist_ok=False)
    manifest={'schema':1,'seed':SEED,'selection':'SHA256(seed + colon + ID), first N; no labels/flags/predictions',
              'question_ids':ids,'size':size,'eligible_count':len(allowed),'development_count':len(dev),
              'excluded_count':len(blocked),'split_sha256':file_hash(root/'data/splits/retrieval_seed2026.json'),
              'lock_sha256':file_hash(root/'outputs/research/LOCKED_DEV_EVAL_MANIFEST.json'),
              'exposure_limit':'Excludes documented exposure only; undocumented historical exposure cannot be certified.',
              'policy':'Working benchmark; retire as independent comparison after result-driven changes.'}
    save(out/'selection.json',manifest)
    inputs=selected_inputs(root,ids)
    save(out/'inputs.json',inputs)
    save(out/'input_receipt.json',{'inputs_digest':digest(inputs),'inputs_sha256':file_hash(out/'inputs.json'),
                                  'selection_sha256':file_hash(out/'selection.json')})
    return manifest


def load_inputs(root: Path, benchmark: Path):
    manifest=json.loads((benchmark/'selection.json').read_text(encoding='utf-8'))
    receipt=json.loads((benchmark/'input_receipt.json').read_text(encoding='utf-8'))
    inputs=json.loads((benchmark/'inputs.json').read_text(encoding='utf-8'))
    allowed,_,_=eligible(root)
    if (receipt['selection_sha256']!=file_hash(benchmark/'selection.json') or
        receipt['inputs_sha256']!=file_hash(benchmark/'inputs.json') or receipt['inputs_digest']!=digest(inputs) or
        [q['id'] for q in inputs]!=manifest['question_ids'] or not set(manifest['question_ids'])<=allowed or
        manifest['split_sha256']!=file_hash(root/'data/splits/retrieval_seed2026.json') or
        manifest['lock_sha256']!=file_hash(root/'outputs/research/LOCKED_DEV_EVAL_MANIFEST.json')):
        raise ContractError('Benchmark identity or partition mismatch')
    return [Question.from_dict(q) for q in inputs]
