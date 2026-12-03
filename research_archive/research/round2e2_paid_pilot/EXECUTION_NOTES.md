# Execution record

Executed free credit/route/liability preflight, exact saved-node provenance preparation, local pilot guard tests, seven paid proof-head requests, frozen-prediction grading with unchanged Score.py, and a final free account/preservation check.

```bash
.venv/bin/python outputs/research/round2e2_paid_pilot/preflight.py
.venv/bin/python outputs/research/round2e2_paid_pilot/pilot.py prepare
.venv/bin/python outputs/research/round2e2_paid_pilot/pilot.py run
.venv/bin/python outputs/research/round2e2_paid_pilot/grade.py
.venv/bin/python outputs/research/round2e2_paid_pilot/finalize.py
```

The existing interpreter's original symlink and network required approved execution outside the restricted filesystem view. No new implementation authorization was requested. No packages were installed. The initial prepare stopped before dispatch because a pilot output subdirectory was absent; the pilot script now creates its own output directories. This involved no production source change and zero paid calls. After preparation, all authorization-pinned sources stayed unchanged.

The guard was exercised locally for the eight-request ceiling, $0.20 conservative reservation ceiling, untouched $0.05 reserve and historical-prefix rejection. No production tests were rerun because production source was not modified. The previous 504-test implementation result remains the reference; this round supplies real inference evidence.

OpenRouter account delta exactly reconciles billed usage. Every physical request was durably reserved in the canonical ledger before dispatch; unknown/failed transport would have opened the circuit and halted the run. There were no such failures. Six first calls completed; only control q222 required one proof retry, and it remained rejected.

Logs: [preflight.log](./preflight.log), [prepare.log](./prepare.log), [pilot_run.log](./pilot_run.log), [grading.log](./grading.log), [final_validation.log](./final_validation.log).
