"""Replay the frozen candidate pools through the real selector and packer."""
import importlib.util
import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("stage10a_replay_builder", HERE / "replay_builder.py")
b = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = b
spec.loader.exec_module(b)


def main():
    runner, corpus, store, fts, auth, module, pipe, limit, questions, plans, prompt_map, traces, bodies = b.load_runtime()
    from kohakurag.types import ContextSnippet
    from wattbot.kohaku_live import render_native_prompt
    from wattbot.common import digest
    import wattbot.stage8d_hybrid as hybrid
    frozen = json.loads((HERE / "replay_outputs.json").read_text(encoding="utf-8"))
    expected = {(r["question_id"], r["arm"], r["top_k"]): r for r in frozen}
    pools = [json.loads(x) for x in (HERE / "CANDIDATE_POOL_RECEIPTS.jsonl").read_text(encoding="utf-8").splitlines()]
    pool_map = {(r["question_id"], r["arm"], r["top_k"]): r for r in pools}

    def snippets_from_frozen(qid):
        r = prompt_map[(qid, "D_P")]
        context = r["prompt"].split("\nContext:\n", 1)[1].split("\n\nReturn STRICT JSON", 1)[0]
        blocks = context.split("\n---\n")
        out = []
        for i, (block, nid) in enumerate(zip(blocks, r["node_ids"])):
            m = re.match(r"^\[ref_id=([^\]]+)\] (.*)$", block, re.S)
            if not m:
                raise AssertionError(f"Malformed frozen C0 context {qid}/{nid}")
            doc, text = m.groups()
            try:
                node = store._sync_get_node(nid)
                meta = dict(node.metadata or {})
                assert text.strip() == node.text.strip()
            except KeyError:
                meta = {"document_id": doc, "source_sha256": corpus.documents[doc]["source_sha256"],
                        "attachment_type": "text", "source_span_id": nid,
                        "source_origin": "authenticated frozen Stage 8F prompt"}
            out.append(ContextSnippet(node_id=nid, document_title=doc, text=text,
                metadata=meta, rank=i, score=0.0))
        return out

    checks = []
    for q, plan in zip(questions, plans):
        base = snippets_from_frozen(q.id)
        expected_c0 = expected[(q.id, "C0", 16)]
        packed, omitted, _, prompt, _ = runner.s8d.fit_snippets(
            module, q, base, limit, must_preserve=[s for s in base if s.node_id in set(prompt_map[(q.id, "A_native")]["node_ids"])])
        body, _, _ = _request(q, packed, module, limit, prompt_map, bodies)
        if ([x.node_id for x in packed] != expected_c0["node_ids"] or omitted
                or b.sha_bytes(prompt.encode()) != expected_c0["prompt_sha256"]
                or digest(body) != expected_c0["request_sha256"]):
            raise AssertionError(f"C0 replay differs on replay: {q.id}")
        checks.append({"question_id": q.id, "arm": "C0", "top_k": 16,
                       "request_sha256": expected_c0["request_sha256"], "passed": True})

        base_ids = {s.node_id for s in base}
        for arm, k in [("N", 16), ("K", 80), ("K", 100), ("K", 120)]:
            pool = pool_map[(q.id, arm, k)]
            candidates = []
            for rank, nid in enumerate(pool["candidate_snippet_ids"]):
                node = store._sync_get_node(nid)
                candidates.append(ContextSnippet(node_id=nid, document_title=(node.metadata or {}).get("document_id", ""),
                    text=node.text, metadata=dict(node.metadata or {}), rank=rank, score=0.0))
            def req_bytes(snippets):
                body, _, _ = _request(q, snippets, module, limit, prompt_map, bodies)
                return len(json.dumps(body).encode("utf-8"))
            selected, audit = hybrid.bounded_dense_preserving_union(base, candidates, plan["queries"],
                request_bytes=req_bytes, supplemental_byte_budget=10_000, max_supplemental_spans=16)
            packed, omitted, _, prompt, _ = runner.s8d.fit_snippets(module, q, selected, limit, must_preserve=base)
            body, _, _ = _request(q, packed, module, limit, prompt_map, bodies)
            want = expected[(q.id, arm, k)]
            if ([x.node_id for x in packed] != want["node_ids"] or omitted
                    or b.sha_bytes(prompt.encode()) != want["prompt_sha256"]
                    or digest(body) != want["request_sha256"]):
                raise AssertionError(f"Deterministic replay differs: {q.id}/{arm}/{k}")
            checks.append({"question_id": q.id, "arm": arm, "top_k": k,
                           "request_sha256": want["request_sha256"], "passed": True})

    (HERE / "DETERMINISM_REPLAY.json").write_text(json.dumps({"checks": len(checks),
        "all_passed": True, "provider_calls": 0, "retrieval_recomputed": False,
        "replayed_frozen_candidate_pools": len(pools), "rows": checks}, indent=2), encoding="utf-8")
    fts.close()
    store._executor.shutdown(wait=True)
    print(f"determinism replay passed {len(checks)} request builds")


def _request(q, snippets, module, limit, prompt_map, bodies):
    from wattbot.kohaku_live import render_native_prompt
    _system, prompt, _ = render_native_prompt(module, q,
        SimpleNamespace(question=q.question, snippets=snippets, matches=[]), context_mode="baseline")
    original, _ = bodies[q.id]
    body = dict(original)
    body["messages"] = [dict(x) for x in original["messages"]]
    body["messages"][1]["content"] = prompt
    request, _ = limit.request(body)
    return request, prompt, prompt


if __name__ == "__main__":
    main()
