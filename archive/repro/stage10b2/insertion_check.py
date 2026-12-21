"""Stage 10B.2 insertion-mechanics check (NOT a selection result).

Selection now abstains for q565 (Fig. 4 / Fig. 5 tie). This check forces the
Fig. 5 "Mixtral" record only to verify that insertion, provenance and
cross-document guards are unchanged: the final request must be byte-identical
to Stage 10B.1's. Also confirms unchanged VERIFIED values on charts whose
status/panels changed for other reasons.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "repro/stage10b1"))
import integrate_q565 as integ  # noqa: E402
from wattbot.visual import figure_evidence as fe  # noqa: E402
from wattbot.evidence import c2_requests as c2  # noqa: E402
from wattbot.contracts import ContractError  # noqa: E402
from wattbot.native.kohaku_live import NATIVE_ANSWER_CONTRACT_CLARITY_V1 as CONTRACT  # noqa: E402

OLD = ROOT / "outputs/research/stage10b1_vector_generalization"
OUT = ROOT / "outputs/research/stage10b2_geometry_repairs"


def verified_values(ex, title=None):
    return [(p.get("panel_title"), c["category"], col["series"], col["total"], col["uncertainty"],
             [(s["legend"], s["value"]) for s in col["segments"]])
            for p in ex.get("panels", []) if p["status"] == "VERIFIED" and (title is None or p.get("panel_title") == title)
            for c in p["categories"] for col in c["columns"] if col["status"] == "VERIFIED"]


def main() -> int:
    target = OUT / "INSERTION_MECHANICS_CHECK.json"
    if target.exists():
        raise SystemExit("Already written; never overwrite")
    requests = integ.frozen_requests()
    body = requests[integ.QID]
    live = json.loads((integ.CAMPAIGN / "PROMPT_AND_EVIDENCE_LIVE.jsonl").read_text(encoding="utf-8-sig"))["records"]
    node_ids = next(r for r in live if r["question_id"] == integ.QID and r["arm"] == "BD")["node_ids"]
    parsed, sources = c2.load_authenticated_corpus(ROOT)
    titles = {d: parsed[d].get("metadata", {}).get("title", d) for d in parsed}
    records, _ = fe.collect_records(body["messages"][1]["content"], node_ids, root=ROOT, sources=sources)
    forced = [r for r in records if r.document_id == "xia2024" and r.figure_label == "Fig. 5" and r.panel_title == "Mixtral"]
    assert len(forced) == 1
    rec = forced[0]
    final, receipt = fe.insert_figure_evidence(body, rec, manifest_sha256=sources["xia2024"]["source_sha256"],
                                               title=titles["xia2024"], task_contract=CONTRACT)
    old_final = (OLD / "FINAL_REQUEST_q565_BD_C2_FIGURE.json").read_bytes()
    old_block = json.loads((OLD / "INTEGRATION_RECEIPT.json").read_text(encoding="utf-8"))["insertion"]["inserted_block"]
    other = next(q for q, b in sorted(requests.items())
                 if "xia2024" not in set(c2.REF_ID.findall(b["messages"][1]["content"])))
    rejections = {}
    for label, fn in (("uncited_document", lambda: fe.insert_figure_evidence(
                          requests[other], rec, manifest_sha256=rec.source_sha256, task_contract=CONTRACT)),
                      ("foreign_pdf_hash", lambda: fe.insert_figure_evidence(
                          body, replace(rec, source_sha256=sources["greenserv2026"]["source_sha256"]),
                          manifest_sha256=rec.source_sha256, task_contract=CONTRACT)),
                      ("manifest_mismatch", lambda: fe.insert_figure_evidence(
                          body, rec, manifest_sha256=sources["greenserv2026"]["source_sha256"], task_contract=CONTRACT))):
        try:
            fn()
            rejections[label] = False
        except ContractError:
            rejections[label] = True
    old_rows = {json.loads(l)["chart_id"]: json.loads(l) for l in
                (OLD / "EXTRACTION_RESULTS.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()}
    new_rows = {json.loads(l)["chart_id"]: json.loads(l) for l in
                (OUT / "EXTRACTION_RESULTS_AFTER.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()}
    unchanged = {
        "xia2024:Fig. 5 (all)": verified_values(old_rows["xia2024:Fig. 5"]["extraction"])
        == verified_values(new_rows["xia2024:Fig. 5"]["extraction_after"]),
        "xia2024:Fig. 6 Mamba": verified_values(old_rows["xia2024:Fig. 6"]["extraction"], "Mamba")
        == verified_values(new_rows["xia2024:Fig. 6"]["extraction_after"], "Mamba"),
        "talukder2026:p10:Figure 15 VERIFIED panel": verified_values(old_rows["talukder2026:p10:Figure 15"]["extraction"])
        == verified_values(new_rows["talukder2026:p10:Figure 15"]["extraction_after"]),
    }
    result = {"note": "Forced record for mechanics only; q565 SELECTION abstains (Fig. 4/Fig. 5 tie).",
              "forced_record": {"figure": rec.figure_label, "panel": rec.panel_title, "page": rec.physical_page,
                                "source_sha256": rec.source_sha256},
              "inserted_block_identical_to_stage10b1": receipt["inserted_block"] == old_block,
              "final_request_identical_to_stage10b1": c2.wire_bytes(final) == old_final,
              "final_wire_bytes": receipt["final"]["wire_bytes"],
              "final_request_sha256": hashlib.sha256(c2.wire_bytes(final)).hexdigest(),
              "cross_document_rejections": rejections, "verified_values_unchanged": unchanged,
              "provider_calls": 0, "labels_read": 0}
    target.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0 if (result["final_request_identical_to_stage10b1"] and all(rejections.values())
                 and all(unchanged.values())) else 1


if __name__ == "__main__":
    raise SystemExit(main())
