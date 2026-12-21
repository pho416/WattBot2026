"""Read completed freezes and publish implementation/results/accounting; no inference."""
from datetime import datetime, timezone
from decimal import Decimal
import json
import os
from pathlib import Path
import socket
import statistics
import subprocess
import zipfile

from wattbot.api_budget import SharedBudget
from wattbot.common import file_hash, workspace_path, write_csv
from wattbot.kohaku_production import selected_head
from wattbot.scientific_run import read
from wattbot.storage import save

root = Path(__file__).resolve().parents[3]
migration = Path(__file__).resolve().parent
duel = root / 'outputs/research/backbone_duel_20261114'
full = duel / 'answer_contract/linux_full_prompt'
confirmation = read(migration / 'STEP6_CONFIRMED_RESULTS.json')
head = read(full / 'evaluation.json')
guard = read(full / 'categorical_scope_guard/evaluation.json')
first = read(migration / 'production_development/evaluation.json')
serialized_replay = read(migration / 'production_development/serialization_replay/evaluation.json')
second = read(migration / 'production_serialized_development/evaluation.json')
tables = read(migration / 'pdf_table_ablation/evaluation.json')
assert not tables['retention_correctness_gate']
policy_path = migration / 'production_selection_serialized.json'
assert selected_head(policy_path) == 'source_bound_scientific'
budget = SharedBudget.for_workspace(root)
receipt = budget.receipt()
ledger = budget._read()
known_legacy_actual = Decimal(0)
for legacy in ledger['legacy']:
    data = read(workspace_path(root, legacy['path']))
    known_legacy_actual += sum((Decimal(str(entry.get('actual_cost', 0))) for entry in data['entries']), Decimal(0))
known_actual = known_legacy_actual + Decimal(receipt['new_actual_dollars'])
unknown_excess = Decimal(receipt['charged_dollars']) - known_actual
new_actual = Decimal(receipt['new_actual_dollars']) - Decimal('0.250566942')
assert known_actual + unknown_excess == Decimal(receipt['charged_dollars'])
costs = {}
for tag in ('kohaku_scientific_contract', 'kohaku_scientific_contract_full_prompt',
            'kohaku_production_native', 'kohaku_production_scientific',
            'kohaku_serialized_native', 'kohaku_serialized_scientific', 'kohaku_scientific_pdf_tables'):
    entries = [entry for entry in ledger['entries'] if entry['candidate'] == tag]
    assert all(entry['status'] == 'completed' for entry in entries)
    costs[tag] = {'physical_calls': len(entries), 'actual_dollars': str(sum(
        (Decimal(entry['actual_cost']) for entry in entries), Decimal(0)))}
assert sum((Decimal(cost['actual_dollars']) for cost in costs.values()), Decimal(0)) == new_actual
accounting = {'schema': 1, 'known_cumulative_actual_dollars': str(known_actual),
    'canonical_completed_actual_dollars': receipt['new_actual_dollars'],
    'known_legacy_actual_dollars': str(known_legacy_actual), 'uncertain_legacy_reservation_excess': str(unknown_excess),
    'conservative_total_liability_dollars': receipt['charged_dollars'],
    'remaining_operational_allowance_dollars': receipt['remaining_working_dollars'],
    'safety_reserve_dollars': '0.20', 'global_authorization_dollars': '2.00',
    'new_this_continuation_actual_dollars': str(new_actual), 'by_candidate': costs,
    'no_budget_reset': True, 'canonical_ledger_sha256': file_hash(budget.path)}
save(migration / 'SCIENTIFIC_CONTINUATION_ACCOUNTING.json', accounting)
rows = []
for candidate, result in confirmation['candidates'].items():
    for row in result['per_question']:
        rows.append({'candidate': candidate, **{key: row.get(key) for key in
            ('id', 'value_correct', 'official_row_score', 'citation_f1', 'diagnosis', 'elapsed_seconds')}})
write_csv(migration / 'confirmation_18_per_question.csv', rows)
rows = []
for cohort, evaluation in [('scientific_head_fresh_8', first), ('serialized_head_disjoint_fresh_8', second)]:
    for candidate, scores in evaluation['scores'].items():
        for row in scores['per_question']:
            rows.append({'cohort': cohort, 'candidate': candidate, **{key: row.get(key) for key in
                ('id', 'value_correct', 'official_row_score', 'citation_f1', 'diagnosis', 'elapsed_seconds')}})
write_csv(migration / 'production_fresh_per_question.csv', rows)
rows = []
for condition, evaluation in [('paid_head', head), ('categorical_guard_replay', guard), ('pdf_table_ablation', tables)]:
    for candidate, scores in evaluation['scores'].items():
        for row in scores['per_question']:
            rows.append({'condition': condition, 'candidate': candidate, **{key: row.get(key) for key in
                ('id', 'value_correct', 'official_row_score', 'citation_f1', 'diagnosis', 'elapsed_seconds')}})
write_csv(migration / 'scientific_26_per_question.csv', rows)
index_receipt = read(migration / 'production_development/index_before_production.json')
index_unchanged = file_hash(Path(index_receipt['path'])) == index_receipt['sha256']
assert index_unchanged
assert file_hash(root / 'Score.py') == '73f3099ae1e680f71abddc5be8a6fd462c693ad021289acf3022f261c7edd5c4'
source_hashes = {str(path.relative_to(root)): file_hash(path) for path in
                list((root / 'wattbot').glob('*.py')) + list((root / 'tests').glob('*.py'))}
status = subprocess.run(['git', 'status', '--short'], cwd=root, check=True, capture_output=True, text=True).stdout
save(migration / 'SCIENTIFIC_CONTINUATION_RECEIPT.json', {'created_at': datetime.now(timezone.utc).isoformat(),
    'hostname': socket.gethostname(), 'workspace': str(root), 'source_hashes': source_hashes,
    'git_status': status, 'original_native_index_unchanged': index_unchanged, 'indexes_rebuilt': 0,
    'windows_inactivity_source': 'explicit USER confirmation, not an independent Windows process observation',
    'gpu_allocated': False, 'tests': '217 passed; three pre-existing scorer Pandas deprecation warnings',
    'primary_backbone': 'kohaku_source_native', 'answer_head': 'source_bound_scientific with categorical guard and lossless serialization',
    'pdf_tables_enabled_in_production': False, 'target_90_percent_achieved': False, 'mission_entirely_finished': False,
    'known_remaining_failures': ['Exact supporting-passage gaps', 'Categorical predicate over-serialization',
        'Semantic operand/year/model scope remains model assessed', 'Citation coverage gaps',
        'Chart pixel numerics and general equation structure are not implemented'], 'accounting': accounting})
snapshot = migration / 'source_after_scientific_continuation.zip'
assert not snapshot.exists()
secret = os.environ.get('OPENROUTER_API_KEY', '').encode()
with zipfile.ZipFile(snapshot, 'x', zipfile.ZIP_DEFLATED) as archive:
    for relative in source_hashes:
        path = root / relative
        assert not secret or secret not in path.read_bytes()
        archive.write(path, relative)

def metrics(scores):
    return f"{round(scores['answer_correctness'] * scores['questions'])}/{scores['questions']} | {scores['official_score']:.6f} | {scores['citation_f1']:.6f}"

latencies = {}
for folder in ('production_development', 'production_serialized_development'):
    records = [read(path) for path in (migration / folder / 'questions').glob('*.json')]
    latencies[folder] = {'median_pipeline_seconds': statistics.median(record['elapsed_seconds'] for record in records),
        'maximum_pipeline_seconds': max(record['elapsed_seconds'] for record in records),
        'note': 'Includes CPU retrieval and proof head; first case includes model cold load.'}
save(migration / 'production_latency.json', latencies)
report = f'''# WattBot — measured implementation continuation

## Result and selected architecture

- The original 18-question confirmation is COMPLETE: all 54 saved candidate/question predictions authenticate against their original freezes. No original confirmation request was rerun, no configuration was mixed into those results.
- Primary backbone remains **provisional native KohakuRAG**: PaperQA2 and Kohaku tie on confirmation correctness/official score/citation F1; Kohaku had lower measured cost and median latency (5.45 s versus 166.70 s). This is an engineering choice, not a confirmed accuracy winner.
- Working production path: pinned native planner → Jina CPU embeddings → native hierarchical KVault search/frequency ranking/parent expansion → native synthesis → bounded source-coordinate/Decimal/unit proof → conservative source-supported native categorical fallback → lossless Boolean/noun-phrase serialization.
- One codebase, existing 122-PDF corpus and native index. PaperQA2 and repaired WattBot remain controls. No generic retriever substitution, no automatic hybrid, no GPU allocation, no index rebuild.

## Frozen confirmation — original results, not new Linux predictions

| Candidate | Correct | Official score | Citation F1 | Historical actual cost |
|---|---:|---:|---:|---:|
| Repaired WattBot | 4/18 | 0.283333 | 0.333333 | $0.013404436 |
| Native PaperQA2 | 10/18 | 0.594074 | 0.637037 | $0.080511758 |
| Native KohakuRAG | 10/18 | 0.594074 | 0.637037 | $0.027129334 |

Per-question outcomes: [confirmation CSV](confirmation_18_per_question.csv). Control had 12 false abstentions; PaperQA2 2; Kohaku 3. Source-document overlap is not exact operand/passage recall. Original eight-question results remain separate historical development evidence.

## Sequential mechanism results

| Condition | Correct | Official score | Citation F1 |
|---|---:|---:|---:|
| Saved native 26-case control | {metrics(head['scores']['saved_native_control'])} |
| New paid complete-original-prompt scientific head | {metrics(head['scores']['checked_answer'])} |
| Deterministic categorical scope guard replay | {metrics(guard['scores']['checked_answer'])} |
| Paid original-PDF table augmentation | {metrics(tables['scores']['pdf_tables'])} |

- Paid head: 39 physical requests, $0.073314348. Four improvements, one categorical regression (q154); **raw head rejected for unguarded deployment**. Corrected mechanisms include source operand/scale calculations, scalar/pair serialization, source-supported Boolean reasoning and exact categorical entity pairs.
- Scope guard preserves an already source-supported minimal native term when a categorical rewrite strictly broadens it. It restores q154 without question-ID rules. The 18/26 result is deterministic saved-response replay, **not independent accuracy**. Original-source operands and changed cases were reviewed before production use.
- Lossless serialization converts an existing explicit True/False verdict to 1/0. It selects an exact expanded source term instead of a redundant matching acronym/level descriptor under a declared noun-phrase length limit. First-production replay improves 5/8 to 7/8, zero paid calls. These gains do not imply new scientific conclusions.
- Native original-PDF cells/headers/bboxes and repeated-header label grouping were implemented/tested. Blind augmentation of all native-retrieved pages produced 131 table packets, 38 new physical requests ($0.075657690), unchanged correctness and worse Citation F1. **Retention fails: keep PDF tables experimental/off in production.** No chart-pixel numerical reading is credited.
- [26-case paired outcomes](scientific_26_per_question.csv). Large table context raises cost/latency and citation distractors; narrower evidence selection needs a separate controlled experiment rather than automatic promotion.

## Actual end-to-end development measurements

Both cohorts were selected by ID hash without labels/reference hints, excluding protected partitions, saved input exposures and canonical paid-journal IDs. They are disjoint. Every cohort froze all predictions before official scoring. They are small permitted development samples, not the 64 locked or 49 frozen evaluation questions. Undocumented prior exposure cannot be certified.

| Cohort / candidate | Correct | Official score | Citation F1 |
|---|---:|---:|---:|
| First fresh 8 — native control | {metrics(first['scores']['native_control'])} |
| First fresh 8 — source-bound production head | {metrics(first['scores']['production'])} |
| Disjoint fresh 8 — native control | {metrics(second['scores']['native_control'])} |
| Disjoint fresh 8 — serialized production head | {metrics(second['scores']['production'])} |

Both production comparisons have zero regressions on previously correct native cases. Costs: $0.031425486 and $0.026116420. Configurations differ by serialization, so no silently pooled accuracy claim. [Fresh paired outcomes](production_fresh_per_question.csv), [pipeline latency](production_latency.json).

Current valid measured production correctness is **5/8 (62.5%) in each fresh cohort**, not 90%+. First cohort failures: Gemma2/BLOOM source-unit/table proof binding, Boolean serialization, overlong equipment phrase. Serializer repairs the latter two in exposed replay. Second cohort: one missing supporting passage, two source-supported categorical predicates include unnecessary surrounding words (`scaled back` and `reducing the scale`); one correct value has incomplete citations. No question-specific lexical hack is installed.

## Readiness, fidelity and regressions

- Linux host verified: {socket.gethostname()}. Source/tests/research/native stores were inspected on the real filesystem; protected scorer SHA remains unchanged. Original native vault hash after both production runs equals its pre-run hash.
- Python 3.11 project venv, CPU-only Torch; original Jina dynamic-code caches must be selected before Transformers import. The first production startup exposed a missing cache environment and made **zero paid calls**; the narrow runtime fix uses the already verified cache, not a download/rebuild.
- 217 offline tests pass. These tests/replays are not independent accuracy. Existing tokenizer/deprecation warnings are disclosed rather than silently changing native tokenization or Score.py.
- Single writer is explicit **USER-confirmed Windows inactivity**, not a fabricated Windows process observation. No reset/clean/checkout/commit/push; old modifications and all historical predictions/receipts remain preserved.
- Source-bound provider receipt uses the official zero per-request fee cap, original token price ceilings, no fallback and required parameters. Actual paid provider/model is recorded per response; historical serving-provider/quantization variability limits architecture-only causal attribution.
- Figures/charts: answer-bearing text/captions only. Full symbolic equation extraction and pixel-derived numerical evidence remain absent. No claim that the original four full multimodal fidelity gates all passed.

## Accounting — one global authorization

- Known authenticated cumulative actual cost: **${known_actual}** = canonical completed ${receipt['new_actual_dollars']} + known legacy actual ${known_legacy_actual}.
- Carried uncertain legacy reservation excess: **${unknown_excess}**, still held; no blind q565/uncertain-work retry.
- Conservative global liability: **${receipt['charged_dollars']}**. Remaining operational allowance: **${receipt['remaining_working_dollars']}**. Safety reserve **$0.20** remains untouched; global authorization remains **$2.00**, not reset.
- Newly spent this continuation: **${new_actual}**, including the $0.031369204 interrupted prompt-reader error below. [Exact ledger reconciliation](SCIENTIFIC_CONTINUATION_ACCOUNTING.json).

## Preserved operational correction

An AST reader initially omitted the frozen `SYSTEM +=` schema-example suffix. The partial Linux variant made 18 completed requests, produced 11 checkpoints and cost $0.031369204 before source revocation stopped further dispatch. It is preserved under `answer_contract/linux_live`, excluded from all accuracy comparisons, and never relabeled as the original protocol. A tested literal-suffix reader restored the entire original prompt in the separate complete 26-case run. A failed intermediate path probe also created an empty scratch vault under `answer_contract/kohaku_index`; it is not the genuine index, is not used, and was not a 122-PDF rebuild.

## Reproduce / resume

From the workspace, securely source the already ignored mode-600 key file with shell tracing off. No key is placed in source or command arguments:

```bash
set +x
. ./.env.openrouter
.venv/bin/python -m wattbot production-run \\
  --output outputs/research/linux_migration_20261115/production_serialized_development \\
  --authorization outputs/research/linux_migration_20261115/production_serialized_development/live_authorization.json \\
  --ownership outputs/research/linux_migration_20261115/windows_single_writer_confirmation.json
.venv/bin/python -m wattbot production-evaluate \\
  --output outputs/research/linux_migration_20261115/production_serialized_development
```

Completed checkpoints are skipped. Exact completed orphan responses replay only for unchanged candidate/question/request hashes; uncertain charges halt. Atomic checkpoints and exclusive run locks remain in place. The active policy is [serialized selection](production_selection_serialized.json); control rollback uses a native-only selection or the preserved source-native control path. [Source receipt](SCIENTIFIC_CONTINUATION_RECEIPT.json).

## Remaining work toward 90%+

This is **not the entire mission finished**. The requested frozen comparison, backbone decision, implemented mechanisms and real production measurements are delivered; the 90%+ objective is unmet. Highest-value next controlled mechanisms are native exact-passage/query recovery and minimal categorical predicate selection, followed by selective—not blind—table evidence. Quantitative figures and equation structure require source-grounded adapters and their own measurement before deployment. Preserve the locked/frozen questions and existing single budget; do not spend merely to repeat completed evaluations.
'''
target = migration / 'WATTBOT_IMPLEMENTATION_RESULTS.md'
assert not target.exists()
target.write_text(report, encoding='utf-8')
print(json.dumps({'report': str(target), 'known_actual_dollars': str(known_actual),
                  'remaining_operational_allowance': receipt['remaining_working_dollars'],
                  'new_paid_calls': sum(cost['physical_calls'] for cost in costs.values())}, indent=2))
