"""Chunk-first hybrid ranking, slot reservations and atomic structural context."""
from __future__ import annotations

from pathlib import Path
import json
import time

from wattbot.common import file_hash
from wattbot.retrieval.fusion import reciprocal_rank_fusion
from wattbot.contracts import ContractError, EvidencePacket, QuestionPlan, RetrievedCandidates, serialized
from wattbot.corpus.store import Corpus


class TokenBudget:
    """One pinned tokenizer for both comparison arms; never silently truncate a table."""
    def __init__(self, maximum: int, encode):
        if maximum < 64:
            raise ContractError("Context budget too small")
        self.maximum, self.encode = maximum, encode

    def count(self, text: str) -> int:
        return len(self.encode(text))

    def fits(self, packets: list[EvidencePacket]) -> bool:
        return self.count(render_context(packets)) <= self.maximum


def render_context(packets: list[EvidencePacket]) -> str:
    return "\n\n".join(json.dumps({"evidence_id":p.id,"doc_id":p.doc_id,"page":p.page,
        "section":p.section_path,"modality":p.modality,"caption":p.caption,
        "slots":p.slots,"text":p.text,"fidelity":p.fidelity},ensure_ascii=False) for p in packets)


def load_budget(root: Path, maximum: int = 10000) -> TokenBudget:
    from transformers import AutoTokenizer
    from wattbot.retrieval.neural_assets import load_asset
    asset = load_asset(root/"data/phase2/models","embedding")
    tokenizer = AutoTokenizer.from_pretrained(asset["snapshot"],local_files_only=True,trust_remote_code=False)
    # Counting a generator context does not feed it into the 512-token BGE
    # encoder. Preserve every token; suppress only this counting-only warning.
    return TokenBudget(maximum,lambda text:tokenizer.encode(
        text,add_special_tokens=False,truncation=False,verbose=False))


class HybridSearch:
    def __init__(self, root: Path, mode: str = "hybrid", depth: int = 80, rerank_pairs: int = 64):
        from wattbot.retrieval.sparse import Retriever
        if mode not in {"bm25","hybrid","hybrid-rerank"} or depth < 1:
            raise ContractError("Invalid retrieval mode/depth")
        self.bm25 = Retriever(root/"indexes/bm25")
        self.dense = self.reranker = None
        self.depth, self.rerank_pairs, self.mode = depth, rerank_pairs, mode
        self.fingerprint = {"mode":mode,"depth":depth,"rerank_pairs":rerank_pairs,
                            "bm25":self.bm25.manifest["index_id"]}
        if mode != "bm25":
            from wattbot.retrieval.dense import DenseRetriever
            self.dense = DenseRetriever(root/"indexes/phase2/bge",root/"data/phase2/models")
            if self.dense.manifest["fingerprint"]["chunks_sha256"] != self.bm25.manifest["fingerprint"]["chunks_sha256"]:
                raise ContractError("Sparse/dense corpora differ")
            self.fingerprint["dense"] = self.dense.manifest["index_id"]
        if mode == "hybrid-rerank":
            from wattbot.retrieval.reranking import PassageReranker
            self.reranker = PassageReranker(root/"data/phase2/models",batch_size=16)
            self.fingerprint["reranker"] = self.reranker.fingerprint

    def one(self, query: str) -> list[dict]:
        sparse = self.bm25.search(query,self.depth,deduplicate=False)
        if self.dense is None:
            return sparse
        dense = self.dense.search_chunks(query)[:self.depth]
        fused = reciprocal_rank_fusion([sparse,dense])
        if self.reranker is None:
            return fused
        # Reuse cached cross-encoder itself, but rank passages instead of collapsing
        # them into a document's fixed three representatives. Preserve full query;
        # overlength queries are explicit errors, never silently scope-truncated.
        tokenizer = self.reranker.tokenizer
        qtokens = len(tokenizer.encode(query,add_special_tokens=False))
        if qtokens > 160:
            raise ContractError("Rerank query exceeds 160 tokens; decompose it explicitly")
        candidates = fused[:self.rerank_pairs]
        windows, owners = [], []
        for c in candidates:
            for w in self.reranker.windows(c):
                if w["token_count"]+qtokens+3 <= 512:
                    windows.append(w["text"])
                    owners.append(c["chunk_id"])
        if not windows:
            return fused
        scores = self.reranker.model.predict([(query,w) for w in windows],batch_size=16,show_progress_bar=False)
        import math
        if len(scores) != len(windows) or not all(math.isfinite(float(s)) for s in scores):
            raise ContractError("Invalid learned reranking scores")
        best = {}
        for cid,s in zip(owners,scores):
            best[cid] = max(best.get(cid,float('-inf')),float(s))
        ranked = sorted((c for c in candidates if c["chunk_id"] in best),
                        key=lambda c:(-best[c["chunk_id"]],c["chunk_id"]))
        seen = {c["chunk_id"] for c in ranked}
        return ranked+[c for c in fused if c["chunk_id"] not in seen]

    def retrieve(self, plan: QuestionPlan, extra_queries=()) -> RetrievedCandidates:
        start = time.perf_counter()
        queries = {"original":plan.question,**{s.id:s.query for s in plan.slots}}
        queries.update({f"recovery{i}":q for i,q in enumerate(extra_queries)})
        cache, rankings = {}, {}
        for key,query in queries.items():
            if query not in cache:
                cache[query] = self.one(query)
            rankings[key] = cache[query]
        return RetrievedCandidates(rankings,{"seconds":time.perf_counter()-start,"queries":queries,
                                             "fingerprint":self.fingerprint})


def grouped_candidates(corpus, candidates):
    """Aggregate matched siblings before context reconstruction.

    Frequency counts independent queries, never overlapping window/sibling
    multiplicity. RRF keeps sparse/dense/cross-encoder scales separate. Kohaku's
    raw score/frequency aggregation is not a learned cross-encoder and is not
    mixed into this RRF score.
    """
    groups={}
    query_names={}
    queries=candidates.trace.get("queries",{})
    for key,hits in candidates.rankings.items():
        query=queries.get(key,key)
        canonical=query_names.setdefault(query,key)
        if canonical!=key:continue
        seen=set()
        for rank,hit in enumerate(hits,1):
            cid=hit["chunk_id"]
            gid=corpus.parents[cid]
            g=groups.setdefault(gid,{"group_id":gid,"seed":cid,"score":0.0,
                "query_ranks":{},"matched_chunks":[]})
            if cid not in g["matched_chunks"]:g["matched_chunks"].append(cid)
            if gid in seen:continue
            seen.add(gid)
            g["query_ranks"][key]=rank
            g["score"]+=1/(60+rank)
    return sorted(groups.values(),key=lambda g:(-g["score"],g["group_id"]))


def assemble(corpus: Corpus, plan: QuestionPlan, candidates: RetrievedCandidates,
             budget: TokenBudget, max_packets: int = 24) -> tuple[list[EvidencePacket],dict]:
    # Expand ranked matches BEFORE spending context on unrelated fused hits.
    # Parents are reconstructed from their source children, not from headings.
    groups=grouped_candidates(corpus,candidates)
    by_group={g["group_id"]:g for g in groups}
    memberships={g["group_id"]:set() for g in groups}
    reserved=[]
    for rank in range(2):
        for slot in plan.slots:
            hits=candidates.rankings.get(slot.id,[])
            for hit in hits[:8]:
                memberships[corpus.parents[hit["chunk_id"]]].add(slot.id)
            if rank<len(hits):
                cid=hits[rank]["chunk_id"]
                reserved.append(cid)
                memberships[corpus.parents[cid]].add(slot.id)
    gids=list(dict.fromkeys([corpus.parents[cid] for cid in reserved]+[g["group_id"] for g in groups]))
    selected,by_id,omitted=[],{},[]
    group_trace=[]

    def add(cid,gid,reason):
        slots=sorted(memberships[gid])
        if cid in by_id:
            old=by_id[cid]
            merged=sorted(set(old.slots)|set(slots))
            prior=old.slots
            old.slots=merged
            if not budget.fits(selected):
                old.slots=prior
                omitted.append({"chunk_id":cid,"reason":"slot_annotation_budget","selection":reason})
                return False
            return True
        p=corpus.packet(cid,slots)
        if len(selected)>=max_packets or not budget.fits(selected+[p]):
            omitted.append({"chunk_id":cid,"reason":"context_budget","selection":reason})
            return False
        selected.append(p);by_id[cid]=p
        return True

    # Protect independent slot seeds before any large parent can consume the cap.
    for cid in reserved:
        add(cid,corpus.parents[cid],"slot_reservation")
    for gid in gids:
        g=by_group[gid]
        seed=g["seed"]
        bundle=corpus.context_chunks(seed)
        if gid not in {corpus.parents[p.chunk_id] for p in selected}:
            if not add(seed,gid,"ranked_seed"):continue
        included=[]
        for cid in bundle:
            if add(cid,gid,"parent_reconstruction" if corpus.parents[cid]==gid else "explicit_media_link"):
                included.append(cid)
        group_trace.append({**g,"context_nodes":corpus.get_context(seed),
            "source_chunks":bundle,"included_chunks":included,
            "complete":len(included)==len(bundle)})
        if len(selected)>=max_packets:break
    # Group relevance is retained; within each selected source group, restore
    # source order so headers/operands do not appear in arbitrary hit order.
    # A linked table remains atomic, on its own original page and evidence ID.
    owner={}
    for i,g in enumerate(group_trace):
        for cid in g["included_chunks"]:owner.setdefault(cid,i)
    selected.sort(key=lambda p:(owner.get(p.chunk_id,-1),corpus.order[p.chunk_id]))
    if not budget.fits(selected):
        raise ContractError("Final context exceeds budget after reconstruction")
    return selected,{"tokens":budget.count(render_context(selected)),"maximum_tokens":budget.maximum,
        "omitted":omitted,"retrieved_slots":[s.id for s in plan.slots if any(s.id in p.slots for p in selected)],
        "selected_packets":len(selected),"context_groups":group_trace,
        "context_order":[p.id for p in selected],"aggregation":"independent-query group RRF, then source reconstruction"}
