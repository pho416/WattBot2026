# Paid run receipt

- Run ID: `20261120T100507Z_a96987b5de`; state: complete, 20/20 paired questions.
- Control: `deepseek/deepseek-v4.1-flash-1017` through Wafer.
- Treatment: `openai/gpt-5.6-luna` through OpenAI Flex.
- Retrieval planner: one control-model request per question; both answer arms received the same retrieval object, evidence packets, answer prompt, parser and document-citation boundary. Prompt hashes matched for all 20 questions.
- Total experiment: 60 completed paid physical requests (20 planners, 20 control answers, 20 treatment answers), USD $0.104332655 actual. The q209 planner/control/treatment requests were already physically completed in the two interrupted attempts and were reused only after request/response hash and rebuilt prompt checks. The final run dispatched 57 new requests costing USD $0.097177356; it did not duplicate q209.
- Model answer costs: control USD $0.023876996; treatment USD $0.079805775. Shared planner cost: USD $0.000649884.
- The first two launcher attempts stopped at deterministic bookkeeping/runtime boundaries; they did not modify journal history. Both defects were repaired before the final frozen run: q209 response reuse normalizes the journal’s one-item question ID only for lookup and verifies request bodies; the per-question retrieval wrapper is restored in `finally`.
- Prediction files were frozen before reading the selected training labels. Official `Score.py` was unchanged. No holdout labels were accessed.
- Offline native cache: 35/35 materialized files hash-verified; 10/10 dynamic Python modules in the isolated Transformers cache match verified local copies. `HF_HUB_OFFLINE` and `TRANSFORMERS_OFFLINE` were enabled. The “downloaded” notices were local dynamic-module cache copies; no model weights were downloaded. Original native index SHA-256 remained `3ce039bb8c166f3aa5c306135197d10b2b5dd277b651976801b20ff3e54edc14`.
- Scientific Proof calls: zero. Automatic retries: zero. Native citation checking confirms cited document IDs were retrieved; it does not independently certify claim-level source support.
- Task ceiling: USD $1.00; remaining authorization by ledger: USD $0.895667345. The stricter USD $0.70 effective allocation has USD $0.595667345 remaining. This is not authorization for another experiment.
- Detailed per-question, score, source-fidelity and cost receipts are in this run’s `deliverables` directory. The earlier incomplete attempt receipts remain intact.
