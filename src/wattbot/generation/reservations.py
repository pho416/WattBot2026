"""Durable reservations, bounded HTTP, explicit approval and fail-closed budgets."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from decimal import Decimal
from pathlib import Path
import base64
import json
import os
import time
import urllib.request
from datetime import datetime, timezone
from functools import partial
from urllib.parse import urlsplit

from wattbot.storage import save, run_lock
from wattbot.generation.transport import bounded_call, ENDPOINT, MODEL
from wattbot.common import digest, file_hash
from wattbot.generation.llm_io import validate_endpoint, NoRedirect, MAX_RESPONSE_BYTES, json_object
from wattbot.contracts import ContractError


def verify_pricing(spec, output, *, total_calls=48):
    """One public catalog call, journaled before HTTP; no redirect or retry."""
    spec.validate()
    if spec.maximum_requests + 1 > total_calls:
        raise ContractError('Reserve one total API call for pricing verification')
    if output.exists():
        raise ContractError('Pricing setup already exists; reconcile before making another API call')
    output.mkdir(parents=True,exist_ok=False)
    url='https://openrouter.ai/api/v1/models'
    journal={'api_calls':1,'retries':0,'status':'reserved','url':url}
    save(output/'catalog_request.json',journal)
    try:
        with urllib.request.build_opener(NoRedirect()).open(url,timeout=30) as response:
            raw=response.read(MAX_RESPONSE_BYTES+1)
        if len(raw)>MAX_RESPONSE_BYTES:
            raise ContractError('Model catalog exceeds bounded size')
        catalog=json_object(raw.decode('utf-8'))
        models=[m for m in catalog['data'] if m.get('id')==spec.model]
        if len(models)!=1:
            raise ContractError(f'Model not in current OpenRouter catalog: {spec.model}; no paid calls made')
        model=models[0]
        save(output/'model.json',model)
        prices=model['pricing']
        limits={'prompt':Decimal(spec.input_dollars_per_million_ceiling),
                'completion':Decimal(spec.output_dollars_per_million_ceiling)}
        for name,limit in limits.items():
            price=Decimal(str(prices[name]))*1000000
            if not price.is_finite() or not 0<=price<=limit:
                raise ContractError(f'Unverified/out-of-budget model price: {name}')
        for name,value in prices.items():
            if name in limits:
                continue
            price=Decimal(str(value))
            ceiling=limits['prompt']/1000000 if name in {'input_cache_read','input_cache_write'} else Decimal(0)
            if not price.is_finite() or not 0<=price<=ceiling:
                raise ContractError(f'Unsupported extra model charge: {name}')
        context=model.get('context_length',0)
        if type(context) is not int or context<spec.maximum_input_bytes+spec.maximum_output_tokens:
            raise ContractError('Unknown/insufficient model context window')
        if not {'max_tokens','temperature','response_format'}<=set(model.get('supported_parameters',[])):
            raise ContractError('Model does not advertise required generation parameters')
        receipt={'model':spec.model,'verified':True,'source_url':url,
                 'checked_at':datetime.now(timezone.utc).isoformat(),'context_limit':context,
                 'input_ceiling':spec.input_dollars_per_million_ceiling,
                 'output_ceiling':spec.output_dollars_per_million_ceiling,'catalog_api_calls':1}
        save(output/'pricing_receipt.json',receipt)
        journal['status']='completed'
        return receipt
    except Exception as error:
        journal.update(status='failed',error=str(error))
        raise
    finally:
        save(output/'catalog_request.json',journal)


@dataclass(frozen=True)
class BudgetSpec:
    model: str = MODEL
    endpoint: str = ENDPOINT
    provider_order: tuple[str, ...] = ()
    maximum_requests: int = 48
    maximum_requests_per_question: int = 2
    retries: int = 0
    maximum_input_bytes: int = 60000
    maximum_output_tokens: int = 8192
    deadline_seconds: int = 120
    maximum_dollars: str = "5.00"
    input_dollars_per_million_ceiling: str = "1.00"
    output_dollars_per_million_ceiling: str = "4.00"
    vision: bool = False

    def validate(self):
        try:
            validate_endpoint(self.endpoint)
        except ValueError as error:
            raise ContractError(str(error)) from error
        if urlsplit(self.endpoint).hostname != 'openrouter.ai' or urlsplit(self.endpoint).path != '/api/v1/chat/completions':
            raise ContractError('This cost-receipt budget adapter requires the OpenRouter chat endpoint')
        if not isinstance(self.model,str) or not self.model.strip() or '/' not in self.model:
            raise ContractError('Explicit OpenRouter model ID required')
        if (not isinstance(self.provider_order,tuple) or
                any(not isinstance(p,str) or not p.strip() for p in self.provider_order)):
            raise ContractError('Provider order must be a tuple of nonempty provider names')
        if self.retries!=0 or not 1<=self.maximum_requests<=10000 or not 1<=self.maximum_requests_per_question<=2:
            raise ContractError("Permits at most 10000 requests, two per question, no retries")
        if not 1<=self.maximum_output_tokens<=16384 or not 0<self.deadline_seconds<=300 or not 1000<=self.maximum_input_bytes<=120000:
            raise ContractError("Invalid token/byte/deadline limits")
        if self.vision:
            raise ContractError("Paid vision requires a separate priced image-token budget; text budget cannot approve it")
        amounts=[Decimal(x) for x in (self.maximum_dollars,self.input_dollars_per_million_ceiling,self.output_dollars_per_million_ceiling)]
        if any(not x.is_finite() or x<=0 for x in amounts):
            raise ContractError("Budget/pricing ceilings must be finite and positive")

    def reservation(self, input_bytes: int) -> Decimal:
        self.validate()
        if input_bytes>self.maximum_input_bytes:
            raise ContractError("Request exceeds input-byte/token upper-bound budget")
        # Conservative UTF-8 byte upper bound for text tokens; output cap includes
        # reasoning. Pricing must be verified before an approval can be used.
        return (Decimal(input_bytes)*Decimal(self.input_dollars_per_million_ceiling)+
                Decimal(self.maximum_output_tokens)*Decimal(self.output_dollars_per_million_ceiling))/Decimal(1000000)


class BudgetedOpenRouter:
    def __init__(self, output: Path, spec: BudgetSpec, *, approved_digest: str,
                 pricing_verified: bool, model_context_limit: int, transport=None):
        spec.validate()
        if approved_digest!=digest(asdict(spec)) or not pricing_verified:
            raise ContractError("Exact budget approval and verified pricing ceilings required before any paid call")
        if not model_context_limit>=spec.maximum_input_bytes+spec.maximum_output_tokens:
            raise ContractError("Model context window must cover conservative byte bound plus output")
        if not os.environ.get("OPENROUTER_API_KEY","").strip():
            raise ContractError("OPENROUTER_API_KEY is missing")
        self.output,self.spec=output,spec
        self.unguarded_live_transport = transport is None
        self.transport=transport if transport is not None else partial(bounded_call,endpoint=spec.endpoint)
        self.current_id=None
        ledger=output/"requests.json"
        self.entries=json.loads(ledger.read_text(encoding="utf-8"))["entries"] if ledger.exists() else []
        if not isinstance(self.entries,list) or len(self.entries)>spec.maximum_requests:
            raise ContractError("Invalid request ledger")
        for n,e in enumerate(self.entries,1):
            if not isinstance(e,dict) or e.get("budget_digest")!=approved_digest or e.get("number")!=n or e.get("status") not in {"reserved","failed","completed"}:
                raise ContractError("Invalid ledger entry or resume budget mismatch")
            if not isinstance(e.get("question_id"),str) or not isinstance(e.get("request_hash"),str):
                raise ContractError("Invalid ledger identity")
            for key in ("reservation_dollars","actual_cost"):
                if key in e and (not Decimal(str(e[key])).is_finite() or Decimal(str(e[key]))<0):
                    raise ContractError("Invalid ledger cost")
            if "reservation_dollars" not in e:
                raise ContractError("Missing durable reservation")
        self.budget_digest=approved_digest
        self.persist()

    def persist(self):
        save(self.output/"requests.json",{"spec":asdict(self.spec),"entries":self.entries})

    def complete(self, system: str, prompt: str, images=()) -> dict:
        if images:
            raise ContractError("Image requests need a separately approved image-priced budget")
        if not self.current_id:
            raise ContractError("Question request scope not set")
        if any(e["status"]!="completed" or "actual_cost" not in e or
               Decimal(e["actual_cost"])>Decimal(e["reservation_dollars"]) for e in self.entries):
            raise ContractError("Prior uncertain, failed or over-budget request: run halted")
        if self.unguarded_live_transport:
            raise ContractError('GLOBAL_BUDGET_REQUIRED: use the canonical guarded backbone comparison, not a per-run paid client')
        input_bytes=len((system+prompt).encode("utf-8"))+512
        reserve=self.spec.reservation(input_bytes)
        spent=sum((max(Decimal(e["reservation_dollars"]),Decimal(str(e.get("actual_cost") or 0))) for e in self.entries),Decimal(0))
        if len(self.entries)>=self.spec.maximum_requests or spent+reserve>Decimal(self.spec.maximum_dollars):
            raise ContractError("Run budget exhausted before request")
        previous=[e for e in self.entries if e["question_id"]==self.current_id]
        if len(previous)>=self.spec.maximum_requests_per_question:
            raise ContractError("Question request limit exhausted")
        if any(e["status"] in {"reserved","failed"} for e in previous):
            raise ContractError("Uncertain/failed prior outcome cannot be automatically retried")
        body={"model":self.spec.model,"messages":[{"role":"system","content":system},{"role":"user","content":prompt}],
              "temperature":0.0,"response_format":{"type":"json_object"},"max_tokens":self.spec.maximum_output_tokens,
              "provider":{"allow_fallbacks":False,"require_parameters":True,
                          "max_price":{"prompt":float(self.spec.input_dollars_per_million_ceiling),
                                       "completion":float(self.spec.output_dollars_per_million_ceiling)}},
              "usage":{"include":True}}
        if self.spec.provider_order:
            body['provider']['order']=list(self.spec.provider_order)
        n=len(self.entries)+1
        entry={"number":n,"question_id":self.current_id,"status":"reserved","budget_digest":self.budget_digest,
               "request_hash":digest(body),"reservation_dollars":str(reserve)}
        self.entries.append(entry)
        save(self.output/f"request-{n:04d}.json",body)
        self.persist()  # crash-unknown attempts remain charged
        start=time.perf_counter()
        try:
            response=self.transport(body,self.spec.deadline_seconds)
            save(self.output/f"response-{n:04d}.json",response)  # raw first, including API errors
            entry["usage"]=response.get("usage",{})
            cost=entry["usage"].get("cost")
            if isinstance(cost,(int,float,str)):
                d=Decimal(str(cost))
                if not d.is_finite() or d<0:
                    raise ContractError("Invalid provider cost receipt")
                entry["actual_cost"]=str(d)
                if d>reserve:
                    raise ContractError("Provider charge exceeded reserved ceiling; stop run")
            else:
                raise ContractError("Provider cost receipt missing; stop pending reconciliation")
            if response.get("error"):
                raise ContractError("Provider returned error; raw response retained")
            choice=response["choices"][0]
            if choice.get("finish_reason")!="stop" or not isinstance(choice["message"]["content"],str):
                raise ContractError("Incomplete/nontext completion; raw usage retained")
            entry["status"]="completed"
            return {"content":choice["message"]["content"],"usage":entry["usage"],
                    "response_id":response.get("id"),"provider":response.get("provider"),"request_number":n}
        except Exception as e:
            entry["status"]="failed"
            if hasattr(e,'raw_response'):
                save(self.output/f"transport-error-{n:04d}.json",
                     {'raw_response':e.raw_response,'http_status':e.http_status})
            key=os.environ.get("OPENROUTER_API_KEY","")
            entry["error"]=str(e).replace(key,"[REDACTED]") if key else str(e)
            raise
        finally:
            entry["seconds"]=time.perf_counter()-start
            self.persist()

