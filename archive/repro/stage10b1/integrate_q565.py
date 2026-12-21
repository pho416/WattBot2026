"""Stage 10B1 integration: VERIFIED figure evidence into the frozen BD+C2 q565 request.

No provider calls, no labels, no oracle values. Fails (status FAIL) unless the
answer-bearing figure relation reaches the exact final serialized request.
"""
from __future__ import annotations

import csv
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from wattbot.visual import figure_evidence as fe  # noqa: E402
from wattbot.evidence import c2_requests as c2  # noqa: E402
from wattbot.contracts import ContractError  # noqa: E402
from wattbot.native.kohaku_live import NATIVE_ANSWER_CONTRACT_CLARITY_V1 as CONTRACT  # noqa: E402

OUT = ROOT / "outputs/research/stage10b1_vector_generalization"
FROZEN = ROOT / "outputs/research/stage11a_bd_c2_native/frozen_replay"
CAMPAIGN = ROOT / "outputs/research/full_development_evaluation/paid_runs/option_c_6e7b8f003a29"
C2_CSV = ROOT / "outputs/research/stage10a_mechanism_selection/final_replay/c2_current/EVIDENCE_COVERAGE_COMPARISON.csv"
QID = "q565"


def frozen_requests():
    out = {}
    for line in (FROZEN / "BD_C2_NATIVE_REQUESTS.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            item = json.loads(line)
            out[item["question_id"]] = item["native_request"]
    return out


def record_from_dict(record: dict) -> fe.FigureEvidenceRecord:
    rows = tuple((r[0], r[1], r[2], r[3], tuple(tuple(p) for p in r[4])) for r in record["rows"])
    return fe.FigureEvidenceRecord(**{**record, "rows": rows})


def build(body, node_ids, sources, titles):
    prompt = body["messages"][1]["content"]
    question = c2.question_from_prompt(prompt)
    unit = c2.UNIT_RE.search(prompt).group(1)
    records, audit = fe.collect_records(prompt, node_ids, root=ROOT, sources=sources)
    record, ranking = fe.select_record(question, unit, records)
    if record is None:
        return None, None, {"collection": audit, "ranking": ranking, "question": question, "unit": unit}
    final, receipt = fe.insert_figure_evidence(body, record, manifest_sha256=sources[record.document_id]["source_sha256"],
                                               title=titles.get(record.document_id), task_contract=CONTRACT)
    return final, receipt, {"collection": audit, "ranking": ranking, "question": question, "unit": unit}


def main() -> int:
    target = OUT / "INTEGRATION_RECEIPT.json"
    if target.exists():
        raise SystemExit("Integration receipt already exists; never overwrite")
    candidate_before = hashlib.sha256((ROOT / "configs/inference/candidate.json").read_bytes()).hexdigest()
    requests = frozen_requests()
    body = requests[QID]
    csv.field_size_limit(10 ** 9)
    snapshot = {r["question_id"]: r for r in csv.DictReader(C2_CSV.open(encoding="utf-8-sig"))}
    frozen_ok = c2.request_identity(body)["stage10a_request_sha256"] == snapshot[QID]["recovered_request_sha256"]
    live = json.loads((CAMPAIGN / "PROMPT_AND_EVIDENCE_LIVE.jsonl").read_text(encoding="utf-8-sig"))["records"]
    node_ids = next(r for r in live if r["question_id"] == QID and r["arm"] == "BD")["node_ids"]
    parsed, sources = c2.load_authenticated_corpus(ROOT)
    titles = {d: parsed[d].get("metadata", {}).get("title", d) for d in parsed}

    final, receipt, selection = build(body, node_ids, sources, titles)
    checks = {"frozen_bd_c2_matches_stage10a": frozen_ok, "figure_record_selected": final is not None}
    status = "FAIL"
    if final is not None:
        again, again_receipt, _ = build(body, node_ids, sources, titles)
        head, tail = body["messages"][1]["content"].split(c2.ANSWER_CONTRACT_MARKER, 1)
        new = final["messages"][1]["content"]
        record = receipt["record"]
        decoded = json.loads(c2.wire_bytes(final).decode("utf-8"))["messages"][1]["content"]
        block = receipt["inserted_block"]
        relation = re.search(r"^Mixtral / Sparse\(bsz=1\): total [0-9.]+ seconds \(±[0-9.]+\)", block, re.M)
        checks.update({
            "original_evidence_prefix_identical": new.startswith(head + "\n\n"),
            "answer_contract_tail_identical": new.endswith(c2.ANSWER_CONTRACT_MARKER + tail),
            "only_authorized_insertion": new == head + "\n\n" + block + c2.ANSWER_CONTRACT_MARKER + tail,
            "system_prompt_identical": final["messages"][0] == body["messages"][0],
            "provider_settings_identical": {k: v for k, v in final.items() if k != "messages"}
            == {k: v for k, v in body.items() if k != "messages"},
            "stage9_contract_validates": (c2.validate_native_bd_body(final, task_contract=CONTRACT) is None),
            "citation_is_cited_document": record["document_id"] in set(c2.REF_ID.findall(head)),
            "record_hash_equals_manifest": record["source_sha256"] == sources[record["document_id"]]["source_sha256"],
            "inserted_text_is_render_of_record": block == fe.render_record(
                record_from_dict(record), titles.get(record["document_id"])),
            "answer_bearing_relation_in_final_wire_request": bool(relation) and relation.group(0) in decoded,
            "no_author_or_label_values_in_request": not any(s in c2.wire_bytes(final).decode("utf-8")
                                                            for s in ("1.97018", "[1.85, 2.1]", "About 2.0 seconds")),
            "within_256000_wire_bytes": receipt["final"]["wire_bytes"] <= c2.MAX_REQUEST_BYTES,
            "within_figure_budget": receipt["extra_request_bytes"] <= fe.MAX_FIGURE_BYTES,
            "deterministic_repeat": c2.wire_bytes(again) == c2.wire_bytes(final) and again_receipt == receipt,
        })
        # Cross-document controls: a request that does not cite the figure's document,
        # and a record whose bound hash belongs to a different PDF.
        rec = record_from_dict(record)
        other_qid = next(q for q, b in sorted(requests.items())
                         if rec.document_id not in set(c2.REF_ID.findall(b["messages"][1]["content"])))
        rejected = []
        for label, fn in (
                ("uncited_document", lambda: fe.insert_figure_evidence(
                    requests[other_qid], rec, manifest_sha256=rec.source_sha256, task_contract=CONTRACT)),
                ("foreign_pdf_hash", lambda: fe.insert_figure_evidence(
                    body, replace(rec, source_sha256=sources["greenserv2026"]["source_sha256"]),
                    manifest_sha256=rec.source_sha256, task_contract=CONTRACT)),
                ("manifest_mismatch", lambda: fe.insert_figure_evidence(
                    body, rec, manifest_sha256=sources["greenserv2026"]["source_sha256"], task_contract=CONTRACT))):
            try:
                fn()
                rejected.append((label, False))
            except ContractError:
                rejected.append((label, True))
        checks["cross_document_controls_rejected"] = all(ok for _, ok in rejected)
        status = "PASS" if all(checks.values()) else "FAIL"
        (OUT / "FINAL_REQUEST_q565_BD_C2_FIGURE.json").write_bytes(c2.wire_bytes(final))
    candidate_after = hashlib.sha256((ROOT / "configs/inference/candidate.json").read_bytes()).hexdigest()
    out = {"schema": "wattbot-stage10b1-integration-v1", "status": status, "question_id": QID,
           "checks": checks, "cross_document_controls_rejected": checks.get("cross_document_controls_rejected"),
           "cross_document_control_detail": rejected if final is not None else None,
           "selection": selection, "insertion": receipt and {k: receipt[k] for k in (
               "inserted_block", "inserted_block_sha256", "baseline", "final", "extra_request_bytes")},
           "record": receipt and receipt["record"],
           "candidate_json_sha256_before": candidate_before, "candidate_json_unchanged": candidate_before == candidate_after,
           "provider_calls": 0, "labels_read": 0, "oracle_read": False}
    target.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"status": status, "checks": checks}, indent=2))
    if receipt:
        print(receipt["inserted_block"])
    return 0 if status == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
