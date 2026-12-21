"""The executable vertical slice; failures propagate to the checkpoint runner."""
from __future__ import annotations

from dataclasses import asdict
import json
import time

from wattbot.contracts import ContractError, EvidenceError, AnswerProof, Question
from wattbot.generation.planning import analyze
from wattbot.retrieval.hybrid import assemble
from wattbot.generation.prompts import SYSTEM, prompt
from wattbot.generation.llm_io import json_object, ModelResponseError
from wattbot.grounding.verification import verify, submission
from wattbot.grounding.verification import anchored
from wattbot.common import digest


class WattBot:
    def __init__(self, corpus, search, budget, generator, *, recovery_rounds=1,
                 max_packets=24, page_recovery=False, media_output=None, vision=False):
        if recovery_rounds not in {0,1}:
            raise ContractError("Only zero or one bounded recovery round")
        if vision and not page_recovery:
            raise ContractError("Vision requires explicit page recovery")
        self.corpus,self.search,self.budget,self.generator=corpus,search,budget,generator
        self.recovery_rounds,self.max_packets=recovery_rounds,max_packets
        self.page_recovery,self.media_output,self.vision=page_recovery,media_output,vision

    def answer(self, q: Question) -> dict:
        start=time.perf_counter()
        plan=analyze(q)
        candidates=self.search.retrieve(plan)
        packets,assembly=assemble(self.corpus,plan,candidates,self.budget,self.max_packets)
        traces,issues=[],[]
        if not packets:
            proof=AnswerProof("abstain","missing_evidence",[],None,None,[],[],[],"No source evidence was retrieved.")
        else:
            proof=None
            for attempt in range(self.recovery_rounds+1):
                # The client preserves raw completion/usage before this parser runs.
                response=self.generator.complete(SYSTEM,prompt(plan,packets,issues),
                    images=[p.image_path for p in packets if p.image_path] if self.vision else [])
                if not isinstance(response,dict):
                    raise ContractError("Generator response must be an object")
                try:
                    raw=json_object(response["content"])
                except (KeyError,TypeError,ModelResponseError) as e:
                    raise ContractError("Malformed generator JSON") from e
                try:
                    proof=verify(raw,plan,packets)
                    decision_stage="generation" if raw.get("status")=="insufficient" else "verified_answer"
                except EvidenceError as e:
                    proof=AnswerProof("abstain",e.reason,[],None,None,[],[],[],str(e))
                    decision_stage="verification"
                    issues.append({"reason":e.reason,"details":str(e)})
                by_packet={p.id:p for p in packets}
                proposed=raw.get("facts",[])
                # Insufficient-evidence replies need not carry answer facts.
                # Answer schemas have already been validated by verify().
                if not isinstance(proposed,list):
                    proposed=[]
                traces.append({"round":attempt,"model_response":response,"proof":asdict(proof),
                    "decision_stage":decision_stage,"evidence_ids":list(by_packet),
                    "context_digest":digest([asdict(p) for p in packets]),
                    "proposed_facts":len(proposed),
                    "anchored_facts":sum(isinstance(f,dict) and f.get("evidence_id") in by_packet
                        and anchored(by_packet[f["evidence_id"]],f.get("quote")) for f in proposed)})
                if proof.status=="answer" or attempt==self.recovery_rounds:
                    break
                issues.append({"reason":proof.reason,"details":proof.explanation})
                extra=raw.get("recovery_queries",[])
                if not isinstance(extra,list) or any(not isinstance(x,str) or not x.strip() or len(x)>500 for x in extra):
                    raise ContractError("Invalid recovery query schema")
                extra=extra[:2] or [s.query+" "+" ".join(plan.scope) for s in plan.slots][:2]
                candidates=self.search.retrieve(plan,extra)
                recovered,assembly=assemble(self.corpus,plan,candidates,self.budget,self.max_packets)
                if self.page_recovery:
                    if self.media_output is None:
                        raise ContractError("Page recovery requires a versioned media directory")
                    # Two original pages at most, selected from current evidence,
                    # not a model-invented source ID or page anchor.
                    seeds=sorted(packets,key=lambda p:(p.modality not in {"figure","math","table"},p.id))[:2]
                    seen=set()
                    for seed in seeds:
                        key=(seed.doc_id,seed.page)
                        if key in seen:
                            continue
                        seen.add(key)
                        page=self.corpus.recover_page(*key,self.media_output)
                        page.slots=list(seed.slots)
                        if self.budget.fits([page]+recovered):
                            recovered=[page]+recovered
                if {p.id for p in recovered}=={p.id for p in packets}:
                    # A further identical-context call is not a recovery strategy.
                    break
                packets=recovered
        result={"id":q.id,"plan":asdict(plan),"candidates":asdict(candidates),
                "evidence":[asdict(p) for p in packets],"assembly":assembly,
                "proof":asdict(proof),"submission":asdict(submission(q,proof)),"rounds":traces,
                "elapsed_seconds":time.perf_counter()-start,"status":proof.status}
        return result
