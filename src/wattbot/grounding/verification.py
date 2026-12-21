"""Validate proofs against supplied evidence; no fallback values or citations."""
from __future__ import annotations

import json
import re

from wattbot.contracts import AnswerProof, ContractError, EvidenceError, EvidencePacket, Question, QuestionPlan, SubmissionAnswer
from wattbot.corpus.store import clean
from wattbot.grounding.numeric import Quantity, calculate, format_quantity, quantity


REASONS={"missing_evidence","contradictory_evidence","unsupported_inference","insufficient_source_fidelity"}


def anchored(packet: EvidencePacket, quote) -> bool:
    return isinstance(quote,str) and len(clean(quote))>=3 and clean(quote) in clean(packet.text)


def quote_offsets(text,quote):
    pattern=r"\s+".join(re.escape(t) for t in quote.split())
    match=re.search(pattern,text)
    if match is None:
        raise ContractError("Could not recover original quote offsets")
    return match.start(),match.end()


def verify(raw: dict, plan: QuestionPlan, packets: list[EvidencePacket]) -> AnswerProof:
    if not isinstance(raw,dict) or raw.get("status") not in {"answer","insufficient"}:
        raise ContractError("Completion must declare answer or insufficient")
    explanation=raw.get("explanation")
    if not isinstance(explanation,str) or not explanation.strip():
        raise ContractError("Nonempty explanation required")
    if raw["status"]=="insufficient":
        reason=raw.get("reason")
        if reason not in REASONS or not isinstance(raw.get("missing"),list) or not raw["missing"]:
            raise ContractError("Insufficient evidence requires specific reason and missing/conflict details")
        return AnswerProof("abstain",reason,[],None,None,[],[],[],explanation)
    required={"facts","expression","claims","scope_checks","answer_type","slot_checks"}
    if not required<=raw.keys() or not all(isinstance(raw[k],list) for k in ("facts","claims","scope_checks","slot_checks")):
        raise ContractError("Incomplete proof schema")
    if raw["answer_type"] not in {"scalar","pair","range","categorical","boolean"}:
        raise ContractError("Unknown answer type")
    if raw["answer_type"]!=plan.answer_type:
        # A question-only plan is advisory for ambiguous pair/range wording; any
        # override is explicit and audited, never silently normalizes an answer.
        if not isinstance(raw.get("type_rationale"),str) or not raw["type_rationale"].strip():
            raise ContractError("Question-type override requires rationale")
    by_packet={p.id:p for p in packets}
    by_fact,quantities={},{}
    for f in raw["facts"]:
        if not isinstance(f,dict) or not {"id","slot","evidence_id","quote"}<=f.keys():
            raise ContractError("Malformed fact")
        if not isinstance(f["id"],str) or f["id"] in by_fact or f["evidence_id"] not in by_packet:
            raise ContractError("Duplicate fact or unknown evidence ID")
        p=by_packet[f["evidence_id"]]
        if not anchored(p,f["quote"]):
            raise EvidenceError("unsupported_inference","Fact quote not present in supplied original evidence")
        if f["slot"] not in {s.id for s in plan.slots}:
            raise ContractError("Unknown required fact slot")
        if "value" in f:
            quantities[f["id"]]=quantity(f,p)
        elif not isinstance(f.get("text"),str) or clean(f["text"]).casefold() not in clean(f["quote"]).casefold():
            raise EvidenceError("unsupported_inference","Categorical fact must be directly present in its supporting quote")
        start,end=quote_offsets(p.text,f["quote"])
        by_fact[f["id"]]=f|{"doc_id":p.doc_id,"page":p.page,"source_sha256":p.source_sha256,
                            "source_start":start,"source_end":end,"original_quote":p.text[start:end]}
    if not by_fact:
        raise EvidenceError("missing_evidence","Answer has no supporting facts")

    used_slots=set()
    for check in raw["slot_checks"]:
        if not isinstance(check,dict) or not {"slot","facts","judgment"}<=check.keys():
            raise ContractError("Invalid slot check")
        if check["judgment"] not in {"supported","missing","conflicting","unknown"}:
            raise ContractError("Unknown slot judgment")
        if check["judgment"]!="supported":
            raise EvidenceError("contradictory_evidence" if check["judgment"]=="conflicting" else "missing_evidence",
                                "Required slot not supported: "+str(check["slot"]))
        if not isinstance(check["facts"],list) or not check["facts"] or any(
                fid not in by_fact or by_fact[fid]["slot"]!=check["slot"] for fid in check["facts"]):
            raise ContractError("Slot support must point to facts assigned to that slot")
        used_slots.add(check["slot"])
    if used_slots!={s.id for s in plan.slots}:
        raise EvidenceError("missing_evidence","Required operands/source facets are missing")

    scope_checks=[]
    for requirement in plan.scope:
        checks=[c for c in raw["scope_checks"] if isinstance(c,dict) and c.get("requirement")==requirement]
        if not checks:
            raise EvidenceError("missing_evidence","Scope not checked: "+requirement)
        for check in checks:
            if check.get("evidence_id") not in by_packet or not anchored(by_packet[check["evidence_id"]],check.get("quote")):
                raise EvidenceError("unsupported_inference","Scope check lacks an original-source anchor")
            if check.get("judgment")!="matched":
                raise EvidenceError("contradictory_evidence" if check.get("judgment")=="conflicting" else "missing_evidence",
                                    "Scope unresolved: "+requirement)
            # Explicit alternative wording requires a rationale and stays marked
            # semantic. Literal matches are deterministic anchors, not entailment.
            literal=clean(requirement).casefold() in clean(check["quote"]).casefold()
            if not literal and not check.get("rationale"):
                raise ContractError("Semantic scope mapping requires an explicit rationale")
            scope_checks.append(check|{"literal_anchor":literal,"semantic_match_is_model_assessed":not literal})

    claims=[]
    referenced=set()
    for claim in raw["claims"]:
        if not isinstance(claim,dict) or not isinstance(claim.get("text"),str) or not isinstance(claim.get("facts"),list) or not claim["facts"]:
            raise ContractError("Each answer claim needs fact IDs")
        if any(fid not in by_fact for fid in claim["facts"]):
            raise ContractError("Claim refers to unknown fact")
        referenced.update(claim["facts"])
        claims.append(claim)
    if not claims:
        raise ContractError("Answer requires a claim-to-source mapping")
    answer_type=raw["answer_type"]
    expression=raw["expression"]
    if answer_type=="categorical":
        if not isinstance(expression,dict) or set(expression)!={"fact"} or expression["fact"] not in by_fact:
            raise ContractError("Categorical answer selects one source fact")
        f=by_fact[expression["fact"]]
        if "text" not in f:
            raise ContractError("Categorical selection needs exact source text")
        value=f["text"].strip()
        used={f["id"]}
    elif answer_type=="boolean" and isinstance(expression,dict) and expression.get("op")=="statement":
        if set(expression)!={"op","fact","verdict","rationale"} or expression["fact"] not in by_fact:
            raise ContractError("Textual Boolean needs anchored statement, verdict and rationale")
        f=by_fact[expression["fact"]]
        if not f.get("text") or expression["verdict"] not in {"entailed","contradicted"} or not expression["rationale"]:
            raise ContractError("Invalid source statement verdict")
        value="1" if expression["verdict"]=="entailed" else "0"
        used={f["id"]}
        claims.append({"text":expression["rationale"],"facts":[f["id"]],"semantic_verdict_is_model_assessed":True})
    else:
        result=calculate(expression,quantities)
        if isinstance(result,list):
            if answer_type not in {"pair","range"} or expression.get("op")!=answer_type:
                raise ContractError("Pair/range shape does not match question proof")
            parts=[format_quantity(x,plan.answer_unit) for x in result]
            value=("(" if answer_type=="pair" else "[")+", ".join(parts)+(")" if answer_type=="pair" else "]")
            used=set().union(*(x.facts for x in result))
        else:
            if answer_type in {"pair","range"}:
                raise ContractError("Requested collection needs both values")
            value=format_quantity(result,"1" if answer_type=="boolean" else plan.answer_unit)
            if answer_type=="boolean" and value not in {"0","1"}:
                raise ContractError("Boolean proof must evaluate to 0/1")
            used=set(result.facts)
    if not used<=referenced:
        raise ContractError("Calculation operands not mapped to claims")
    # All required facets must participate in the final proof, not merely appear
    # among unused extracted facts. Corroboration is allowed via explicit claims.
    contributing=used|referenced
    if {by_fact[f]["slot"] for f in contributing}!={s.id for s in plan.slots}:
        raise EvidenceError("missing_evidence","Answer proof drops a required source facet")
    # A qualifier on an unrelated packet cannot validate an operand. Each scope
    # check declares the facts it governs; same-document supporting text is
    # permitted, but the semantic binding remains explicitly model assessed.
    governed=set()
    for check in scope_checks:
        fact_ids=check.get("facts")
        if not isinstance(fact_ids,list) or not fact_ids or any(f not in contributing for f in fact_ids):
            raise ContractError("Scope checks must identify contributing fact IDs")
        source=by_packet[check["evidence_id"]]
        if any(by_fact[f]["doc_id"]!=source.doc_id for f in fact_ids):
            raise EvidenceError("unsupported_inference","Scope borrowed from another document")
        if any(by_fact[f]["evidence_id"]!=source.id for f in fact_ids) and not check.get("rationale"):
            raise ContractError("Cross-passage scope binding requires rationale")
        governed.add(check["requirement"])
    if governed!=set(plan.scope):
        raise ContractError("Incomplete scope bindings")
    citations=sorted({by_fact[f]["doc_id"] for f in contributing})
    return AnswerProof("answer","supported",[by_fact[f] for f in sorted(contributing)],expression,value,
                       claims,citations,scope_checks,explanation)


def submission(question: Question, proof: AnswerProof) -> SubmissionAnswer:
    return SubmissionAnswer(question.id,proof.value if proof.status=="answer" else "is_blank",
        question.answer_unit,json.dumps(proof.citations) if proof.status=="answer" else "is_blank",proof.explanation)
