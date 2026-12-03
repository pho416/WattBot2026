"""Write source-authenticated intermediate candidate pool receipts."""
from __future__ import annotations

import asyncio
import importlib.util
import json
import sys
import time
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("stage10a_replay_builder", HERE / "replay_builder.py")
builder = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = builder
spec.loader.exec_module(builder)


def main():
    (runner, corpus, store, fts, auth, module, _pipe, _limit, questions, plans,
     prompt_map, traces, _bodies) = builder.load_runtime()
    from kohakurag.datastore import matches_to_snippets
    import wattbot.stage8d_hybrid as hybrid
    output = json.loads((HERE / "replay_outputs.json").read_text(encoding="utf-8"))
    by_key = {(r["question_id"], r["arm"], r["top_k"]): r for r in output}
    rows = []
    search_metrics = {k: {"wall_seconds": 0.0, "cpu_seconds": 0.0, "query_calls": 0,
                          "candidate_return_count": 0} for k in (16, 80, 100, 120)}

    async def expand(matches):
        if not matches:
            return []
        return await matches_to_snippets(matches, store, parent_depth=1, child_depth=0, dedup="none")

    for q, plan in zip(questions, plans):
        qid = q.id
        c0 = by_key[(qid, "C0", 16)]
        t = traces[qid]
        dense_ids = list(t["dense_node_ids"])
        dense = [SimpleNamespace(node=store._sync_get_node(n), score=0.0) for n in dense_ids]
        raw_by_k = {}
        for k in (16, 80, 100, 120):
            per_query = []
            for query in plan["queries"]:
                wt, ct = time.perf_counter(), time.process_time()
                hits = runner.s8d.search_sidecar(fts, store, query, limit=k)
                search_metrics[k]["wall_seconds"] += time.perf_counter() - wt
                search_metrics[k]["cpu_seconds"] += time.process_time() - ct
                search_metrics[k]["query_calls"] += 1
                search_metrics[k]["candidate_return_count"] += len(hits)
                per_query.append(hits)
            aggregated = hybrid.aggregate_query_rankings(per_query)
            for match in aggregated:
                auth.match(match)
            raw_by_k[k] = aggregated

        direct = {m.node.node_id: m for m in raw_by_k[16]}
        for match in dense:
            direct.setdefault(match.node.node_id, match)
        seen = set(direct) | set(c0["node_ids"])
        neighbors = []
        for match in direct.values():
            node = match.node
            if not node.parent_id:
                continue
            parent = store._sync_get_node(node.parent_id)
            try:
                pos = parent.child_ids.index(node.node_id)
            except ValueError:
                continue
            for nid in parent.child_ids[max(0, pos - 1):pos] + parent.child_ids[pos + 1:pos + 2]:
                if nid in seen:
                    continue
                node2 = store._sync_get_node(nid)
                if (node2.metadata or {}).get("document_id") != (node.metadata or {}).get("document_id"):
                    continue
                auth.match(SimpleNamespace(node=node2))
                neighbors.append(SimpleNamespace(node=node2, score=match.score))
                seen.add(nid)
        n_snips = asyncio.run(expand(neighbors))
        for snippet in n_snips:
            auth.match(SimpleNamespace(node=store._sync_get_node(snippet.node_id)))
        rows.append({"question_id": qid, "arm": "N", "top_k": 16,
            "planner_queries_sha256": builder.sha_bytes(json.dumps(plan["queries"], ensure_ascii=False,
                separators=(",", ":")).encode()),
            "dense_candidate_ids": dense_ids,
            "retrieved_candidate_ids": [m.node.node_id for m in raw_by_k[16]],
            "expanded_candidate_ids": [m.node.node_id for m in neighbors],
            "candidate_snippet_ids": [s.node_id for s in n_snips],
            "candidate_provenance": [_provenance(s.node_id, store) for s in n_snips],
            "source_authentication_passed": True})

        base_ids = set(c0["node_ids"])
        for k in (80, 100, 120):
            matches = raw_by_k[k]
            extra = [m for m in matches if m.node.node_id not in base_ids]
            snippets = asyncio.run(expand(extra))
            for snippet in snippets:
                auth.match(SimpleNamespace(node=store._sync_get_node(snippet.node_id)))
            rows.append({"question_id": qid, "arm": "K", "top_k": k,
                "planner_queries_sha256": builder.sha_bytes(json.dumps(plan["queries"], ensure_ascii=False,
                    separators=(",", ":")).encode()),
                "retrieved_candidate_ids": [m.node.node_id for m in matches],
                "expanded_candidate_ids": [m.node.node_id for m in extra],
                "candidate_snippet_ids": [s.node_id for s in snippets],
                "candidate_provenance": [_provenance(s.node_id, store) for s in snippets],
                "source_authentication_passed": True})

    (HERE / "CANDIDATE_POOL_RECEIPTS.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows), encoding="utf-8")
    (HERE / "CANDIDATE_SEARCH_COST.json").write_text(json.dumps(search_metrics, indent=2), encoding="utf-8")
    fts.close()
    store._executor.shutdown(wait=True)
    print(f"authenticated {len(rows)} intermediate candidate pools")


def _provenance(node_id, store):
    node = store._sync_get_node(node_id)
    meta = node.metadata or {}
    return {"node_id": node_id, "document_id": meta.get("document_id"), "page": meta.get("page"),
        "source_sha256": meta.get("source_sha256"), "text_sha256": builder.sha_bytes(node.text.encode()),
        "parent_id": node.parent_id}


if __name__ == "__main__":
    main()
