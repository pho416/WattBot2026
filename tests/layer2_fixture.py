"""Synthetic answer-stage fixture shared by the pipeline tests (one request, one raw answer, two cited sources)."""
import json

Q = 'What is the value?'; U = 'units'
MSG = 'Additional info (JSON): ' + json.dumps({'answer_unit': U}) + '\n\nQuestion: ' + Q + '\n\nContext:\n[ref_id=first] The value is 4.\n---\n[ref_id=second] A separate necessary factor is 2.\n---\n\nReturn STRICT JSON with the following keys, in this order:\n- explanation\n\nJSON Answer:'
REQ = {'model': 'fixed', 'messages': [{'role': 'system', 'content': 'fixed'}, {'role': 'user', 'content': MSG}], 'max_tokens': 8192}
RAW = json.dumps({'explanation': 'The value is 4 and factor is 2.', 'answer': '4', 'answer_value': '4', 'ref_id': ['first', 'second'], 'other': 'preserve'})
META = {'first': {}, 'second': {}}
