"""Fail-closed offline adapter for authenticated visual receipts; no dispatch."""
from __future__ import annotations
import copy
import hashlib
import json
from pathlib import Path
from repro.stage14_gave.native_integration import source_candidates, figure_bytes, enrich
from wattbot.native_c2_challenger import request_bytes

SOURCE_KEYS = ('document_id', 'page', 'figure', 'source_sha256', 'region')
FORBIDDEN = {'answer', 'answerable', 'answer_unit', 'selected_answer', 'final_answer'}

def _identity(selected):
    return {key: selected[key] for key in SOURCE_KEYS}

def _hash(raw):
    return hashlib.sha256(raw).hexdigest()

def _valid_evidence(evidence):
    if not isinstance(evidence, dict) or FORBIDDEN.intersection(evidence):
        return False
    if not isinstance(evidence.get('chart_type'), str) or not evidence['chart_type'].strip():
        return False
    if any(not isinstance(evidence.get(k), list) for k in ('observations', 'relations', 'conflicts')):
        return False
    if not evidence['observations'] and not evidence['relations']:
        return False
    try:
        json.dumps(evidence, allow_nan=False)
    except (TypeError, ValueError):
        return False
    return True

def auto_enrich_v6(body, node_ids, root, receipt, image_path, *, expected_config, limit=3, dpi=144, max_request_bytes=256000):
    """Return enriched request; reject any mismatch, never call a provider.

    Receipt source/config fields are recorded by the trusted local orchestration
    at extraction time, not inferred from the candidate after generation.
    """
    candidates = source_candidates(body, node_ids, root, limit)
    if not candidates:
        raise ValueError('No relevant authenticated figure candidate')
    selected = candidates[0]
    raster = Path(image_path).read_bytes()
    digest = _hash(raster)
    if digest != _hash(figure_bytes(selected, root, dpi)):
        raise ValueError('Image does not match authenticated PDF region')
    if not isinstance(receipt, dict) or receipt.get('status') != 'ok' or receipt.get('eos') is not True:
        raise ValueError('Extraction incomplete')
    if receipt.get('image_sha256') != digest:
        raise ValueError('Receipt image hash mismatch')
    if receipt.get('source') != _identity(selected):
        raise ValueError('Receipt source identity mismatch')
    if not isinstance(expected_config, dict) or not expected_config or receipt.get('extraction_config') != expected_config:
        raise ValueError('Extraction configuration mismatch')
    if receipt.get('model_revision') != expected_config.get('model_revision'):
        raise ValueError('Model revision mismatch')
    if receipt.get('prompt_sha256') != expected_config.get('prompt_sha256') or not isinstance(receipt.get('prompt_sha256'), str) or len(receipt['prompt_sha256']) != 64:
        raise ValueError('Extraction prompt digest mismatch')
    raw = receipt.get('output_text')
    if not isinstance(raw, str):
        raise ValueError('Missing generated output')
    raw = raw.strip()
    if raw.startswith('```'):
        lines = raw.splitlines()
        if len(lines) < 3 or lines[-1].strip() != '```':
            raise ValueError('Incomplete generated output')
        raw = '\n'.join(lines[1:-1]).strip()
    try:
        decoded = json.loads(raw)
    except (ValueError, TypeError) as exc:
        raise ValueError('Invalid generated output') from exc
    if decoded != receipt.get('evidence_json'):
        raise ValueError('Parsed evidence does not match generated output')
    if not _valid_evidence(receipt.get('evidence_json')):
        raise ValueError('Invalid raw evidence')
    evidence = receipt.get('reconciled_evidence')
    if evidence is None:
        evidence = receipt['evidence_json']
    if not _valid_evidence(evidence):
        raise ValueError('Invalid reconciled evidence')
    validation = {'status':'unverified', 'method':'structural-first-independent-review',
                  'candidate_count':len(candidates), 'receipt_prompt_sha256':receipt['prompt_sha256'],
                  'model_revision':receipt['model_revision'], 'image_sha256':digest,
                  'extraction_config':expected_config}
    result = enrich(body, selected, evidence, validation, image_path,
                    'Qwen visual observations plus question-independent structural checks',
                    root=root, dpi=dpi, max_request_bytes=max_request_bytes)
    return {'body':result, 'selected':selected, 'candidate_figures':candidates,
            'request_bytes':request_bytes(result), 'dispatch_performed':False}

def enrich_or_fallback(body, *args, **kwargs):
    """On a rejected extraction, return an unchanged independent baseline body."""
    try:
        result = auto_enrich_v6(body, *args, **kwargs)
        result['status'] = 'enriched'
        return result
    except (ValueError, KeyError, OSError) as exc:
        return {'status':'fallback', 'reason':str(exc), 'body':copy.deepcopy(body),
                'request_bytes':request_bytes(body), 'dispatch_performed':False}
