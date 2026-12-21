# WattBot2026 architecture

## Canonical path

`python -m wattbot inference` is the run-scoped entrypoint. It loads the pinned
KohakuRAG KVault index, performs Kohaku retrieval and native answer generation,
then uses the configured source-bound answer head and the existing answer/source
validation before exporting the official CSV. Retrieval/index construction is
not part of ordinary inference. Run protocol, source identities, checkpoints,
and output exports are stored below the selected ignored `outputs/` run folder.

The CLI default remains the `candidate` profile. The candidate's native context
and prompt are baseline-mode. The canonical candidate also has its configured
source-bound proof stage, so its final answers are not the same as the Stage 8B
native-only A predictions.

## Native-first optional proof

`native_first_proof_on_abstention` is a separately selectable opt-in profile:

1. Run the native Kohaku path.
2. Validate the native output contract.
3. Return a valid nonblank native result as a complete record, without proof.
4. On native abstention, call the existing Scientific Proof path.
5. Accept only the existing source-bound proof result; otherwise abstain.
6. Export the selected arm through the existing submission contract.

It does not use confidence routing, an LLM judge, or answer/citation mixing. This
policy is not the default and its development replay is not a production accuracy
claim.

## Experimental profiles

- `semantic_candidate`: baseline-first optional semantic evidence recovery after
  a recoverable validated failure. It remains experimental.
- `proof_only` variants: diagnostic proof-head ablations. They do not replace the
  canonical default.
- `native_evidence_v1`: native-first path with authenticated source locators in
  native context.
- `native_evidence_prompt_v1`: same locators plus the Stage 8B question-aware
  answer instructions.

Stage 8B's A/B/C runner performed native-only generation on shared frozen
retrieval, and deliberately made no Scientific Proof calls. Its A/B/C scores
therefore measure the native prompt/evidence variants only; they do not measure
the complete profile outputs with proof-on-abstention.

Citation canonicalization in the Stage 8B experiment accepts canonical retrieved
document IDs unchanged. An exact node ID is canonicalized only when an
authenticated retrieval record maps that exact node uniquely to the same
verified document. This authenticates the cited document identity, not the
scientific entailment of the answer.

## Evidence and output contracts

Source packets retain document/page/node identities, original text and hashes
where available. Derived or summarized evidence is not a new authority. The
source-bound proof evaluator, coordinate/source checks, deterministic numerical
checks and official answer/citation export remain authoritative for the paths
that use them. Native nonblank answers are not silently replaced by proof in the
native-first profile.

The competition scorer consumes its own CSV schema; submission export also
requires source URLs and supporting materials. Authentic document provenance
must not be described as claim-level support unless the claim is actually
supported by the source passage.
