"""Generate a readable report from measured artifacts, without model selection."""
from __future__ import annotations

import json
from pathlib import Path

from .common import read_csv


def report(output: Path, processed: Path) -> dict:
    metrics = json.loads((output / "bm25_metrics.json").read_text(encoding="utf-8"))
    stats = json.loads((processed / "statistics.json").read_text(encoding="utf-8"))
    audit = json.loads((output / "corpus_audit.json").read_text(encoding="utf-8"))
    manifest = json.loads((processed / "parse_manifest.json").read_text(encoding="utf-8"))
    predictions = read_csv(output / "bm25_predictions.csv")
    failures = read_csv(output / "retrieval_failures.csv")
    overall = metrics["overall"]
    lines = ["# Phase 1 measured BM25 baseline", "", "This is document retrieval evaluation, not a leaderboard score. No answers were generated.", "",
             f"Corpus: {audit['metadata_documents']} metadata records, {audit['valid_pdfs']} readable PDFs, "
             f"{audit['pages']:,} physical pages. Missing/unreadable PDFs under the audit checks: {len(audit['missing_or_invalid'])}. "
             f"Native-text-poor pages: {audit['empty_text_pages']}.", "",
             f"Index input: {stats['documents']} documents, {stats['pages']:,} parsed pages, "
             f"{stats['sections']:,} sections, {stats['chunks']:,} chunks. "
             f"Oversized atomic tables: {stats['oversized_chunks']}. "
             f"Content types: {stats['content_types']}.", "",
             f"Extraction: {stats['complete_documents']} complete documents; partial/failed: {stats['partial_or_failed']}. "
             f"{sum(len(d.get('warnings', [])) for d in manifest['documents'])} page warning records. "
             "See parse_manifest.json and extraction.log for the exact affected pages. Readable does "
             "not guarantee conformance or lossless extraction: compressed-stream warnings in cottier2024 "
             "and font/image warnings elsewhere require source review.", "",
             "## Document retrieval", "",
             f"Evaluated {overall['questions']} labeled questions; {overall['citation_eligible_questions']} "
             f"with reference documents and {overall['no_reference_questions']} without. Recall averages the "
             "fraction of each question's complete gold citation set retrieved. No-reference questions are "
             "excluded from citation metrics. Evidence-level recall and abstention accuracy are not evaluated.", ""]

    def format_metrics(name: str, m: dict) -> str:
        if not m["citation_eligible_questions"]:
            return f"- {name}: {m['questions']} questions, no citation-eligible questions."
        recall = ", ".join(f"R@{k} {m[f'recall@{k}']:.4f}" for k in (1, 5, 10, 20))
        precision = ", ".join(f"P@{k} {m[f'precision@{k}']:.4f}" for k in (1, 5, 10, 20))
        return (f"- {name} (n={m['citation_eligible_questions']}): {recall}; MRR {m['mrr']:.4f}; "
                f"{precision}; any-ref@20 {m['hit_rate@20']:.4f}; all-refs@20 {m['all_refs@20']:.4f}.")

    lines += [format_metrics("All labeled data (descriptive)", overall), ""]
    for group in ("by_partition", "by_question_type", "by_cohort"):
        lines += [f"## {group.replace('_', ' ').capitalize()}", ""]
        lines += [format_metrics(name, m) for name, m in metrics[group].items()]
        lines += [""]
    lines += ["## Latency", "",
              f"Warm CPU query latency: mean {overall['latency_ms_mean']:.2f} ms, "
              f"p50 {overall['latency_ms_p50']:.2f} ms, p95 {overall['latency_ms_p95']:.2f} ms. "
              "Includes query tokenization, scoring every chunk, exact document deduplication, and result "
              "materialization; excludes initial index load and parsing. No throughput or cold-start claim.", "",
              "## Missed papers", "",
              f"{sum(float(p.get('recall@20') or 1) < 1 for p in predictions if p.get('eligible') == 'True')} "
              "citation-bearing questions miss at least one gold paper in the top 20; "
              f"{sum(float(p.get('hit_rate@20') or 1) == 0 for p in predictions if p.get('eligible') == 'True')} "
              f"retrieve none of their gold papers. The failure CSV contains {len(failures)} cases: "
              "top-1 any-reference ranking misses and/or incomplete gold sets at 20. "
              f"Unindexed gold references: {metrics['gold_coverage']['unindexed_ref_ids']}.", ""]
    for flag in ("Table", "Figure", "Math", "CrossPaper"):
        eligible = [p for p in predictions if flag in p["question_types"].split(";") and p.get("eligible") == "True"]
        misses = [p for p in eligible if float(p["recall@20"]) < 1]
        rank_misses = [p for p in eligible if float(p["hit_rate@1"]) == 0]
        lines += [f"### {flag}", "", f"{len(misses)} / {len(eligible)} questions miss one or more gold documents at 20; "
                  f"{len(rank_misses)} have no correct document at rank 1.", ""]
        # Show development examples first; validation cases remain descriptive only.
        cases = misses or rank_misses
        cases.sort(key=lambda p: (p["partition"] != "development", float(p["recall@20"]), p["id"]))
        for p in cases[:3]:
            hits = json.loads(p["retrieved_chunks"])
            top = hits[0] if hits else None
            lines += [f"- {p['id']} ({p['partition']}): {p['question']}",
                      f"  Gold {p['gold_ref_ids']}; gold ranks {p['gold_ranks']}; "
                      f"top paper {top['doc_id'] if top else 'none'}. "
                      f"R@20={float(p['recall@20']):.3f}."]
        lines += [""]
    dev = metrics["by_partition"]["development"]
    dev_multi = [p for p in predictions if p["partition"] == "development" and len(json.loads(p["gold_ref_ids"])) > 1]
    multi_recall = sum(float(p["recall@20"]) for p in dev_multi) / len(dev_multi) if dev_multi else None
    lines += ["## Next experiment", "",
              "Choose experiments using development results only. This full report exposes the original "
              "holdout, which must not become a repeated tuning target. The lock prevents evaluating a "
              "different index against that validation partition through the same split path.", ""]
    if metrics["gold_coverage"]["unindexed_ref_ids"]:
        lines += ["Repair source/extraction coverage first, then re-evaluate using an appropriate fresh holdout."]
    elif dev["hit_rate@20"] < 0.95:
        lines += [f"Development any-ref@20 is {dev['hit_rate@20']:.4f}; candidate recall is still limiting. "
                  "Next compare BM25 against BM25 + a locally available dense retriever with reciprocal-rank "
                  "fusion, using development labels only and keeping parsing fixed. Report both any-ref "
                  "and all-ref recall before adding a reranker."]
    else:
        lines += [f"Development any-ref@20 is {dev['hit_rate@20']:.4f} versus any-ref@1 {dev['hit_rate@1']:.4f}; "
                  "next test a local reranker on the frozen BM25 top-20 document candidates, evaluating "
                  "development top-1 ranking while preserving candidate recall."]
    if multi_recall is not None:
        lines += ["", f"Development multi-reference R@20 is {multi_recall:.4f} over {len(dev_multi)} questions. "
                  "Track this separately when testing query decomposition or document/section aggregation; "
                  "max-chunk scoring may favor one strongly matching paper over complementary sources."]
    lines += ["", "## Extraction limitations and manual inspection", "",
              "A visual comparison of agl2025 physical page 26 confirmed that the table and caption were "
              "retained, but the layout model split the 2024 header into an extra empty column. Treat "
              "cell structure as provisional. Caption-like headings are handled explicitly to avoid "
              "creating spurious sections. Figure pixels and mathematical semantics are not verified. "
              "OCR is disabled. The five native-text-poor pages in iea2025 have no native images/drawings; "
              "one was visually confirmed as a blank spacer. In contrast, gao2025 physical page 15 "
              "contains an image-based lifecycle infographic whose labels are absent from the text layer "
              "and this index. Amazon2023 physical page 98 is a logo/back-cover page. These checks "
              "illustrate why a text-poor warning alone is not an evidence-recall measurement.", "",
              "Three full-text, manually inspectable cases (success, miss, and multi-reference) are in "
              "retrieval_examples.md and retrieval_examples.json. Each includes the question, gold IDs, "
              "and top-three retrieved chunks with page, section, score and stable chunk ID.", "",
              "## Reproducibility", "",
              "The fixed configuration was selected before label evaluation: 400 lexical-token text "
              "chunks; atomic tables; title/section context; Lucene BM25 k1=1.5, b=0.75; English "
              "stopwords, no stemming. Seed 2026 creates 196 development / 49 validation questions. "
              "Dependencies are recorded in requirements-baseline.txt and metric protocol metadata. "
              "Input PDFs, raw CSVs, downloader and Score.py remain unchanged. No Git commit was made.", ""]
    manual = output / "manual_failure_analysis.md"
    if manual.exists():
        lines += ["## Manual failure review", "", manual.read_text(encoding="utf-8"), ""]
    (output / "baseline_report.md").write_text("\n".join(lines), encoding="utf-8")
    return {"report": str(output / "baseline_report.md")}

