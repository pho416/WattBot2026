"""Mock-transport CP orchestration. This module cannot make network calls.

The request builder is injected to allow the actual Stage 17 CP assembler to be
connected once GPU visual prerequisites are restored. No historical ledgers or
question caches are read. Not authorized or sufficient for paid execution.
"""
from __future__ import annotations
import hashlib
import json
from decimal import Decimal, ROUND_CEILING
from pathlib import Path
from typing import Any, Callable
from repro.stage15.stage15_runner import Stage15BudgetLedger, parse_native_answer
from repro.stage18b.planner_controls import PLANNER_PRESETS, run_planner
from repro.post_oracle.prv_unified import resolve_prv_planner_queries
from repro.stage17.submit_pipeline import export_submission_csv, parse_ref_id_list
from repro.cp_runtime.assembly import _REF, validate_resume, wire_bytes
from wattbot.common import digest

MODEL = 'deepseek/deepseek-v4.1-flash-1017'
PROVIDER = {'allow_fallbacks': False, 'only': ['wafer/us'],
            'max_price': {'prompt': 0.036, 'completion': 0.5, 'request': 0}}
IN_RATE = Decimal('0.000000036')
OUT_RATE = Decimal('0.0000005')
CONTEXT = 1048576

class ExactMockLedger(Stage15BudgetLedger):
    """Reuse the ledger with exact decimal accounting; no rounding of committed cost."""
    def summary(self):
        rows=self._read()['entries']
        confirmed=sum((Decimal(e['actual_cost_usd']) for e in rows if e['status']=='completed'),Decimal(0))
        unresolved=sum((Decimal(e['reserved_usd']) for e in rows if e['status'] not in ('completed','cancelled')),Decimal(0))
        return {'total_committed_usd':str(confirmed+unresolved), 'unresolved_reservations_usd':str(unresolved)}
    def settle(self, number, *, status, actual_cost_usd=None, meta=None):
        data=self._read(); entry=data['entries'][number-1]
        if entry['status']!='reserved': raise ValueError('reservation already settled')
        entry['status']=status
        if actual_cost_usd is not None: entry['actual_cost_usd']=str(actual_cost_usd)
        if meta: entry.update(meta)
        self._save(data)

class MockCPRun:
    """Sequential, isolated synthetic pipeline; no HTTP client exists in this class."""
    def __init__(self, *, out_dir: Path, cap: Decimal, transport: Callable, existing_reservation: Decimal = Decimal(0)):
        if cap <= 0 or existing_reservation < 0 or existing_reservation > cap: raise ValueError('invalid budget')
        self.out=Path(out_dir); self.out.mkdir(parents=True,exist_ok=True)
        self.ledger=ExactMockLedger(self.out/'mock_ledger.json',hard_cap=cap)
        if Decimal(self.ledger._read()['authorized_cap_usd']) != cap:
            raise ValueError('ledger cap differs from originally authorized cap')
        self.transport=transport; self.floor=existing_reservation
        self.checkpoint=self.out/'mock_predictions.jsonl'
        self.cache=self.out/'mock_responses.json'
        if not self.cache.exists(): self._save_cache({})
    def _save_cache(self, obj):
        tmp=self.cache.with_suffix('.tmp'); tmp.write_text(json.dumps(obj,ensure_ascii=False)+'\n'); tmp.replace(self.cache)
    def _dispatch(self, body: dict, *, qid: str, stage: str):
        body=json.loads(json.dumps(body)); body['provider']=PROVIDER
        wire=wire_bytes(body); sha=digest(body); key=stage+':'+qid+':'+sha
        cache=json.loads(self.cache.read_text()); rows=self.ledger._read()['entries']
        if any(e['status'] not in ('completed','cancelled') for e in rows): raise RuntimeError('unresolved reservation; no retry')
        matches=[e for e in rows if e['arm_id']==stage and e['question_id']==qid and e['status']=='completed']
        if matches:
            if len(matches)!=1 or matches[0]['request_sha256']!=sha or key not in cache: raise RuntimeError('cache identity or settlement mismatch')
            return cache[key], body
        if body.get('model') != MODEL or int(body.get('max_tokens',0))<=0 or int(body['max_tokens'])>8192: raise ValueError('request model/output limit')
        if len(wire)>256000: raise ValueError('wire limit')
        # Full advertised context is a conservative input reservation, not an estimate.
        reserve=(Decimal(CONTEXT)*IN_RATE+Decimal(body['max_tokens'])*OUT_RATE).quantize(Decimal('.000000001'),rounding=ROUND_CEILING)
        n=self.ledger.reserve(arm_id=stage,cohort='synthetic',question_id=qid,model_id=MODEL,
            request_sha256=sha,wire_bytes=len(wire),max_tokens=int(body['max_tokens']),reserved_usd=reserve,reserve_floor_usd=self.floor)
        import time as _t; _t0=_t.time()
        try:
            response=self.transport(json.loads(json.dumps(body)))
            usage=response['usage']; cost=Decimal(str(usage['cost']))
            if response.get('provider')!='Wafer' or response.get('model')!=MODEL: raise ValueError('provider/model mismatch')
            if not cost.is_finite() or cost<0 or cost>reserve: raise ValueError('invalid or above-reservation cost')
            cache[key]=response; self._save_cache(cache)
            self.ledger.settle(n,status='completed',actual_cost_usd=cost,meta={'wire_sha256':hashlib.sha256(wire).hexdigest()})
            with (self.out/'requests.jsonl').open('a',encoding='utf8') as _f:   # persistence only: exact effective request + full response
                _f.write(json.dumps({'stage':stage,'question_id':qid,'request_sha256':sha,'wire_sha256':hashlib.sha256(wire).hexdigest(),'latency_s':round(_t.time()-_t0,3),'cost_usd':str(cost),'usage':usage,'request':body,'response':response},ensure_ascii=False)+'\n')
        except BaseException:
            self.ledger.settle(n,status='uncertain'); raise
        return response,body
    def run_case(self, row: dict, *, build_cp_request: Callable):
        qid=row['id']; q=row['question']; unit=row.get('answer_unit') or 'is_blank'
        saved={}
        def send_planner(body):
            response, effective=self._dispatch(body,qid=qid,stage='planner'); saved['effective']=effective
            return 200,json.dumps(response)
        receipt=run_planner(qid=qid,question=q,model_id=MODEL,cfg=PLANNER_PRESETS['P0'],send=send_planner)
        if receipt.get('fallback_reason')=='provider_error': raise RuntimeError('planner dispatch failed; no fallback after uncertain transport')
        queries,repair=resolve_prv_planner_queries(qid=qid,question=q,answer_unit=unit,p0_queries=receipt['queries'])
        request,provenance=build_cp_request(queries)
        if not provenance.get('visible_ref_ids'): raise ValueError('missing visible source receipt')
        visible=set()
        for msg in request.get('messages',[]):
            content=msg.get('content')
            if isinstance(content,str): visible.update(_REF.findall(content))
        if visible != set(provenance['visible_ref_ids']): raise ValueError('visible source receipt does not match request')
        if provenance.get('final_request_sha256') and provenance['final_request_sha256']!=digest(request):
            raise ValueError('builder request receipt identity mismatch')
        effective=dict(request); effective['provider']=PROVIDER
        if self.checkpoint.exists():
            records=[json.loads(line) for line in self.checkpoint.read_text().splitlines() if line.strip()]
            prior=[r for r in records if r['question_id']==qid]
            if len(prior)>1: raise RuntimeError('duplicate checkpoint')
            if prior:
                validate_resume(prior[0],effective)
                if prior[0]['receipt']['visible_ref_ids']!=provenance['visible_ref_ids']: raise ValueError('provenance changed')
                return prior[0]
        response,effective=self._dispatch(request,qid=qid,stage='m1')
        choice=response['choices'][0]; content=choice['message']['content']
        pred=parse_native_answer(content,q,unit,deterministic_v2=True)
        refs=parse_ref_id_list(pred.get('ref_id'))
        if set(refs)-set(provenance['visible_ref_ids']): raise ValueError('ungrounded citation')
        record={'question_id':qid,'status':'completed','request_sha256':digest(effective),
                'wire_sha256':hashlib.sha256(wire_bytes(effective)).hexdigest(), 'receipt':provenance,
                'planner_request_sha256':digest(saved['effective']), 'planner_repair':repair,
                'raw_content':content,'prediction':pred}
        with self.checkpoint.open('a',encoding='utf8') as f: f.write(json.dumps(record,ensure_ascii=False)+'\n');f.flush()
        return record
    def export(self, rows, path, metadata):
        return export_submission_csv(self.checkpoint,rows,path,metadata_index=metadata,strict_cp=True)


def stage17_builder(row: dict, *, visual_record: dict, build_dir: Path, cfg=None) -> Callable:
    """Connect mock orchestration to the actual offline Stage 17 builder.

    Requires a fresh directory and explicit visual receipt. This performs no
    inference; a visual receipt must come from a separately verified producer.
    """
    import asyncio
    import tempfile
    from repro.stage17.submit_pipeline import SubmissionPipelineConfig, run_unified_pipeline
    if cfg is None: cfg=SubmissionPipelineConfig(enable_rafr_visual=True,enable_vl_reranker=True)
    def build(queries):
        inputs={'rows':[row], 'p0_queries_by_q':{row['id']:queries},
                'visual_receipts_by_q':{row['id']:visual_record}}
        build_dir.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='cp-build-',dir=build_dir) as td:
            from repro.cp_runtime.frozen_b5 import frozen_b5_config
            with frozen_b5_config():
                result=asyncio.run(run_unified_pipeline(mode='validate',out_dir=Path(td),cfg=cfg,
                                                        dry_run=True,cp_offline_inputs=inputs))
            records=[json.loads(l) for l in Path(result['checkpoint']).read_text().splitlines() if l.strip()]
        if len(records)!=1 or records[0]['question_id']!=row['id']: raise RuntimeError('invalid Stage 17 build result')
        built=records[0]; actual=built['receipt']['prv_planner'].get('final_queries')
        if actual != queries: raise RuntimeError('Stage 17 guarded plan changed during reconstruction')
        return built['final_request'],built['receipt']
    return build
