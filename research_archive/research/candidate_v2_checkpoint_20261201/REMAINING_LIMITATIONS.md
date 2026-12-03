# Remaining limitations

- The canonical CLI produces a native Kohaku/proof request rather than the evaluated Frozen CP request. It does not implement the experimental Exact or tolerance E5 orchestration.
- `repro/cp_runtime/assembly.py` requires an already-built pre-R request, visible-node IDs and explicit visual receipts. The existing CP path does not construct equivalent fresh planner/retrieval/visual inputs in the canonical CLI. Its research dependencies include hardcoded research FTS paths. A fresh-equivalence claim would be unsupported.
- An authenticated, production-owned CP construction chain and its input/receipt contracts must be implemented and tested without making runtime imports from `experiments`, `outputs`, or historical runners. This requires more than exposing a profile or copying a vote helper.
- Candidate-v2 citation lock and parser/grounding depend on research modules, and its model-generated verdict is not an independent semantic verifier. The canonical citation schema and budget path need explicit parity.
- Full integrated replay coverage is 0/59 because no canonical candidate_v2 path has been established. q176 has a compatible experimental vote and Layer 2 skip; q009 lacks a verifier response for its selected locked answer; q171 lacks its v2 adaptive trajectory.
- q029, q052, q176 and q150 remain unresolved; no measured integrated 0.960 result exists.
- Historical unrelated modifications remain in the working tree. No staging, Git commit, push, default-profile switch, or production promotion occurred.
