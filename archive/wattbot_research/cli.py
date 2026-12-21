"""The research-era WattBot CLI (all commands up to 2026-12-21), kept so archived runners and tests can still be called.

    python -m wattbot_research.cli <command>   (with archive/ and src/ on PYTHONPATH)
"""
import argparse
import json
from pathlib import Path


def main(argv=None):
    import sys as _sys
    _argv = list(_sys.argv[1:] if argv is None else argv)
    if _argv[:1] == ['ask']:       # argparse REMAINDER cannot start with an option; hand over directly
        from wattbot.ask import main as ask_main
        raise SystemExit(ask_main(_argv[1:]))
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='command', required=True)
    s = sub.add_parser('inference', help='Canonical native+scientific runner: frozen profiles, offline validation and run-scoped checkpoints/CSV')
    s.add_argument('action', choices=['prepare', 'dry-run', 'authorize', 'preflight', 'smoke', 'run', 'export', 'campaign'])
    s.add_argument('--profile', choices=['baseline', 'control', 'candidate', 'semantic_step4',
        'semantic_candidate', 'native_first_proof_on_abstention', 'native_evidence_v1',
        'native_evidence_prompt_v1', 'answer_contract_candidate'], default='candidate')
    s.add_argument('--cohort', default='full',
                   help='full, frozen smoke, or an exposed development-singleton:<question-id>')
    s.add_argument('--output', type=Path, required=True, help='Fresh run directory under outputs/runs/')
    s.add_argument('--authorization', type=Path, help='New explicit run-specific authorization; draft templates cannot dispatch')
    s.add_argument('--maximum-actual-spend-usd', help='For authorize only: explicit capped allocation, up to USD 0.60')
    s.add_argument('--confirmation', help='For authorize only: explicit user spending authorization text')
    s.add_argument('--ownership-confirmation', help='For authorize only: explicit single-writer confirmation text')
    s.add_argument('--runtime3-cache-adapter', action='store_true',
                   help='Opt in to verified run-local HF cache materialization for candidate or semantic development smoke runs')
    s.add_argument('--step01-actionable-guard', action='store_true',
                   help='Initialize the semantic STEP 01 guard for semantic_candidate optional recovery')
    for name in ('run', 'submit'):
        s = sub.add_parser(name, help='Run development benchmark' if name == 'run' else 'Generate all 317 test answers')
        s.add_argument('--benchmark', type=Path, default=Path('outputs/core_v2/working_v1'))
        s.add_argument('--output', type=Path, required=True)
        s.add_argument('--model', required=True)
        s.add_argument('--provider', action='append', default=[])
        s.add_argument('--max-dollars', default='5.00')
        s.add_argument('--approve-spend', required=True, help='Explicit approval equal to --max-dollars')
        s.add_argument('--max-calls', type=int, default=48, help='All calls, including one pricing catalog request; zero retries')
        s.add_argument('--input-price-ceiling', default='1.00', help='Dollars per million input tokens')
        s.add_argument('--output-price-ceiling', default='4.00', help='Dollars per million output tokens')
        s.add_argument('--context-tokens', type=int, default=10000)
        s.add_argument('--max-output-tokens', type=int, default=8192)
        s.add_argument('--deadline', type=int, default=120)
        s.add_argument('--retrieval', choices=['bm25', 'hybrid', 'hybrid-rerank'], default='hybrid-rerank')
        s.add_argument('--resume', action='store_true')
    s = sub.add_parser('cp', help='Opt-in canonical Frozen CP profiles (frozen_cp, candidate_v2): build | run; paid dispatch fails closed')
    s.add_argument('rest', nargs=argparse.REMAINDER, help='arguments of wattbot.pipeline.run')
    s = sub.add_parser('ask', help='Simple interface to the frozen candidate_v2 pipeline: one question, ids, a file or all; see wattbot ask --help')
    s.add_argument('rest', nargs=argparse.REMAINDER)
    s = sub.add_parser('evaluate', help='Official Score.py grading of a completed development run')
    s.add_argument('--benchmark', type=Path, default=Path('outputs/core_v2/working_v1'))
    s.add_argument('--run', type=Path, required=True)
    s = sub.add_parser('smoke', help='Offline real-corpus end-to-end plumbing check; no API')
    s.add_argument('--output', type=Path, default=Path('outputs/smoke'))
    s = sub.add_parser('query', help='Inspect sparse corpus retrieval without API')
    s.add_argument('query')
    s.add_argument('--top-k', type=int, default=10)
    s = sub.add_parser('table-evidence', help='Experimental native PDF cell/header geometry; no API or index writes')
    s.add_argument('--doc-id', required=True)
    s.add_argument('--page', type=int, required=True)
    s = sub.add_parser('paperqa-check', help='Pinned upstream ingestion/search boundary only; no inference or API')
    s.add_argument('--output', type=Path, required=True)
    s.add_argument('--reference', type=Path, default=Path('E:/ref_repos/paper-qa'))
    for name in ('backbone-run', 'backbone-evaluate'):
        s = sub.add_parser(name, help='Real guarded native comparison' if name == 'backbone-run' else 'Grade completed frozen paired predictions')
        s.add_argument('--protocol', type=Path, default=Path('outputs/research/backbone_duel_20261114'))
        s.add_argument('--candidate', action='append', choices=['repaired_wattbot', 'paperqa_source_native', 'kohaku_source_native'], required=True)
        s.add_argument('--reference-root', type=Path, default=Path('E:/ref_repos'))
    s = sub.add_parser('paperqa-agent-check', help='Synthetic upstream ToolSelector/search/evidence/synthesis wiring; no paid API or accuracy measurement')
    s.add_argument('--output', type=Path, required=True)
    s.add_argument('--reference', type=Path, default=Path('E:/ref_repos/paper-qa'))
    s.add_argument('--boundary', type=Path, default=Path('outputs/research/paperqa_native_boundary_20261114/native'))
    s = sub.add_parser('backbone-freeze', help='Freeze question-only paired protocol and protected-data policy; no inference')
    s.add_argument('--output', type=Path, required=True)
    s.add_argument('--reference-root', type=Path, default=Path('E:/ref_repos'))
    s.add_argument('--snapshot-receipt', type=Path, required=True)
    s.add_argument('--size', type=int, default=8)
    sub.add_parser('inference-environment', help='Boolean key presence in Python and its spawned HTTP worker; no secret output or API calls')
    for name in ('scientific-run', 'scientific-evaluate'):
        s = sub.add_parser(name, help='Frozen native answer-head experiment; no index rebuild')
        s.add_argument('--protocol', type=Path, required=True)
        s.add_argument('--output', type=Path, required=True)
        if name == 'scientific-run':
            s.add_argument('--authorization', type=Path, required=True)
            s.add_argument('--ownership', type=Path, required=True)
    for name in ('production-run', 'production-evaluate'):
        s = sub.add_parser(name, help='Selected native backbone on frozen permitted development inputs')
        s.add_argument('--output', type=Path, required=True)
        if name == 'production-run':
            s.add_argument('--authorization', type=Path, required=True)
            s.add_argument('--ownership', type=Path, required=True)
    s = sub.add_parser('kohaku-check', help='Pinned source/dependency/native import gate; no model download or inference')
    s.add_argument('--reference', type=Path, default=Path('E:/ref_repos/KohakuRAG'))
    s.add_argument('--output', type=Path, required=True)
    s = sub.add_parser('parse', help='Parse the original corpus')
    s.add_argument('--metadata', type=Path, default=Path('data/raw/metadata.csv'))
    s.add_argument('--papers', type=Path, default=Path('data/papers'))
    s.add_argument('--output', type=Path, default=Path('data/processed'))
    s.add_argument('--chunk-size', type=int, default=400)
    s.add_argument('--limit', type=int)
    s = sub.add_parser('index', help='Build the sparse index')
    s.add_argument('--chunks', type=Path, default=Path('data/processed/chunks.jsonl'))
    s.add_argument('--output', type=Path, default=Path('indexes/bm25'))
    s = sub.add_parser('download', help='Download original source corpus')
    s.add_argument('--metadata', default='data/raw/metadata.csv')
    s.add_argument('--out', default='data/papers')
    s.add_argument('--workers', type=int, default=3)
    s.add_argument('--delay', type=float, default=1.0)
    s.add_argument('--timeout', type=float, default=35.0)
    s.add_argument('--retries', type=int, default=2, help='Source downloads only; model calls never retry')
    s.add_argument('--force', action='store_true')
    s.add_argument('--dry-run', action='store_true')
    args = p.parse_args(argv)
    root = Path(__file__).resolve().parents[2]
    if args.command == 'inference':
        from wattbot.native.submission_run import canonical_main
        if args.action == 'authorize':
            if (not args.authorization or not args.maximum_actual_spend_usd or
                    not args.confirmation or not args.ownership_confirmation):
                p.error('inference authorize requires --authorization, --maximum-actual-spend-usd, --confirmation and --ownership-confirmation')
        semantic_development = (args.profile == 'semantic_candidate' and
                                _semantic_development_cohort(args.cohort))
        cache_development = (args.profile in {'candidate', 'semantic_candidate'} and
                             _semantic_development_cohort(args.cohort))
        runtime_flags = args.runtime3_cache_adapter or args.step01_actionable_guard
        runtime_actions = {'dry-run', 'run', 'smoke'}
        if runtime_flags and (not cache_development or args.action not in runtime_actions):
            p.error('runtime3 cache and STEP 01 guard require candidate or semantic_candidate full/development execution')
        if args.step01_actionable_guard and not semantic_development:
            p.error('STEP 01 guard requires semantic_candidate development execution')
        if args.action in runtime_actions and semantic_development and not args.runtime3_cache_adapter:
            p.error('semantic development execution requires --runtime3-cache-adapter')
        if args.action in {'run', 'smoke'} and semantic_development and not args.step01_actionable_guard:
            p.error('semantic development run requires --step01-actionable-guard')
        if args.action == 'authorize':
            result = canonical_main(root, args)
        elif args.runtime3_cache_adapter:
            from wattbot_research.native_cache_adapter import activate
            with activate(root, args.output, step01_guard=args.step01_actionable_guard,
                          deny_network=args.action == 'dry-run'):
                result = canonical_main(root, args)
        else:
            result = canonical_main(root, args)
    elif args.command == 'production-run':
        import asyncio
        from wattbot.native.production_run import run
        result = asyncio.run(run(root, args.output.resolve(), args.authorization.resolve(), args.ownership.resolve()))
    elif args.command == 'production-evaluate':
        from wattbot.native.production_run import evaluate
        result = evaluate(root, args.output.resolve())
    elif args.command == 'scientific-run':
        from wattbot.native.scientific_run import run
        result = run(root, args.protocol.resolve(), args.output.resolve(),
                     args.authorization.resolve(), args.ownership.resolve())
    elif args.command == 'scientific-evaluate':
        from wattbot.native.scientific_run import evaluate
        result = evaluate(root, args.protocol.resolve(), args.output.resolve())
    elif args.command == 'ask':
        from wattbot.ask import main as ask_main
        raise SystemExit(ask_main(args.rest))
    elif args.command == 'cp':
        from wattbot.pipeline.run import main as cp_main
        raise SystemExit(cp_main(args.rest))
    elif args.command == 'backbone-run':
        from wattbot_research.backbone_live import run
        result = [run(root, args.protocol.resolve(), candidate, args.reference_root.resolve()) for candidate in args.candidate]
    elif args.command == 'backbone-evaluate':
        from wattbot_research.backbone_live import evaluate
        result = evaluate(root, args.protocol.resolve(), args.candidate)
    elif args.command in {'run', 'submit'}:
        from wattbot.generation.reservations import BudgetSpec
        from wattbot.native.runner import run
        spec = BudgetSpec(model=args.model, provider_order=tuple(args.provider),
            maximum_dollars=args.max_dollars, maximum_requests=args.max_calls - 1,
            maximum_output_tokens=args.max_output_tokens, deadline_seconds=args.deadline,
            input_dollars_per_million_ceiling=args.input_price_ceiling,
            output_dollars_per_million_ceiling=args.output_price_ceiling)
        result = run(root, args.benchmark.resolve(), args.output.resolve(), spec,
            approved_dollars=args.approve_spend, total_calls=args.max_calls,
            task='development' if args.command == 'run' else 'submission', mode=args.retrieval,
            tokens=args.context_tokens, resume=args.resume)
    elif args.command == 'evaluate':
        from wattbot.evaluation import evaluate_run
        result = evaluate_run(root, args.benchmark.resolve(), args.run.resolve())
    elif args.command == 'smoke':
        from wattbot_research.smoke import offline_smoke
        result = offline_smoke(root, args.output.resolve())
    elif args.command == 'query':
        from wattbot.retrieval.sparse import Retriever
        result = Retriever(root / 'indexes/bm25').search(args.query, args.top_k, deduplicate=False)
    elif args.command == 'table-evidence':
        from dataclasses import asdict
        from wattbot.corpus.store import Corpus
        result = [asdict(packet) for packet in Corpus.load(root).recover_tables(args.doc_id, args.page)]
    elif args.command == 'paperqa-check':
        from wattbot.native.paperqa_runtime import check
        result = check(root, args.output.resolve(), args.reference.resolve())
    elif args.command == 'paperqa-agent-check':
        from wattbot.native.paperqa_agent import offline_check
        result = offline_check(root, args.output.resolve(), args.reference.resolve(), args.boundary.resolve())
    elif args.command == 'backbone-freeze':
        from wattbot.native.backbone_protocol import freeze
        result = freeze(root, args.output.resolve(), args.reference_root.resolve(), args.snapshot_receipt.resolve(), args.size)
    elif args.command == 'inference-environment':
        from wattbot.generation.api_budget import execution_environment
        result = execution_environment()
    elif args.command == 'kohaku-check':
        from wattbot_research.kohaku_runtime import check
        result = check(args.reference.resolve(), args.output.resolve())
    elif args.command == 'parse':
        from wattbot.corpus.parsing import parse_corpus
        result = parse_corpus(args.metadata, args.papers, args.output, args.chunk_size, args.limit)
    elif args.command == 'index':
        from wattbot.corpus.indexing import build_index
        result = build_index(args.chunks, args.output)
    else:
        from wattbot.corpus.download import download
        download(args)
        return
    print(json.dumps(result, indent=2, ensure_ascii=False))


def _semantic_development_cohort(cohort):
    """Recognize canonical cohorts that may use the verified runtime adapters.

    canonical_inputs remains authoritative for development eligibility and
    manifest path validation. Runtime adapters remain explicit CLI opt-ins.
    """
    if cohort in {'full', 'smoke'}:
        return True
    manifest_prefix = 'development-manifest:'
    if isinstance(cohort, str) and cohort.startswith(manifest_prefix):
        relative = cohort[len(manifest_prefix):].replace('\\', '/')
        return bool(relative.startswith('outputs/research/') and ':' not in relative and
                    all(part not in {'', '.', '..'} for part in relative.split('/')))
    prefix = 'development-singleton:'
    if not isinstance(cohort, str) or not cohort.startswith(prefix):
        return False
    question_id = cohort[len(prefix):]
    return bool(question_id and ':' not in question_id and question_id.strip() == question_id)


if __name__ == "__main__":
    main()
