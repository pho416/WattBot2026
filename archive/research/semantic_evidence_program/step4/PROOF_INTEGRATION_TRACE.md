# Step 04 canonical proof trace

## Before this session

The recovered implementation already followed canonical_run, the inherited production answer method, Step 01 planning, kohaku_live retrieval, Step 02 assembly, optional Step 03 recovery and refine_native. Its prompt seam included semantic navigation and recovered packet admission. Its view retained mutable packets, graph validation permitted extra directed edges, and diagnostic tracing captured the pre-navigation prompt.

## Current canonical route

```text
submission_run.canonical_run
  SubmissionKohakuWattBot, inherited KohakuWattBot.answer
    optional plan_question_requirements
    kohaku_live.pipeline / kohaku_live.answer
      pinned KohakuRAG retrieval runtime
    assess_semantic_evidence
      canonical_kohaku_evidence / EvidenceChainAssembler.assemble
    optional recover_evidence_gaps
      controller returns typed report, public result uses as_dict
    SubmissionKohakuWattBot.refine_native
      KohakuWattBot.refine_native
        scientific.native_packets
        prepare_view and corpus-bound recovered admission
        scientific.refine, at most two attempts
          source_prompt
            optional ordered_prompt
            semantic_prompt / append_navigation
            final diagnostic packed_prompt
          existing proof completion adapter
          semantic_evaluator packet-binding check
            optional candidate operand wrapper
              evaluate_source_bound
                scientific.evaluate_proof / fact_value
              verify_operand_bindings
    serialize_answer
  existing checkpoint / citation export pathway
```

The active reference symlink resolves to outputs/research/linux_migration_20261115/upstream/kohaku at revision f3d27c8d24616b75508795766355632640979e5b. source_prompt uses the existing FinQA row renderer. Original quote-coordinate normalization uses the existing TAT-QA grouping helper. scientific_run.run is the separate legacy runner.

## Captured four-mode requests

All modes use the identical original two-document fixture. Every mode has one injected proof completion, one accepted evaluator call and zero physical model/provider calls. Evaluator packet order is study then model. Ordering changes model-visible source order. Semantic integration adds two anchored chains. These four inputs admit zero recovered packets.

| Mode | System bytes | User bytes | Normalized request bytes | Prompt source order | User SHA-256 |
| --- | --- | --- | --- | --- | --- |
| baseline | 5195 | 947 | 6860 | study → model | 747bbe945e63e48f727addb89253bb540e9c6e788a72a662c538a9e62e4aae8c |
| ordering_only | 5195 | 947 | 6860 | model → study | d4f657ad48f561af1526edeb100b378360f9a7cd7c431fe8da677258fdb361c8 |
| semantic_only | 5195 | 2781 | 8850 | study → model | fc400961af89f6e706936f715bf0deb992bbebb7b9180f1d18a21a1c919aa905 |
| combined | 5195 | 2781 | 8850 | model → study | 8750ddd101af85c23ebf68ac7c92cced6cd921d8641d405171a4ee02582a67a4 |

All four system hashes are 393d7033438461857066ee60956eca1c13cce2b86a2c2d6a5d4a90b43daf87e5. Exact system/user strings, full request hashes, packet objects and evaluator decisions are in [current_four_mode.json](test_receipts/current_four_mode.json). Every recorded request hash matches the preserved historical fixture. The baseline hash comparison is byte-exact.

## Recovered bridge example

The initial native fixture contains only kohaku:model-paper:s1:p1:s1. The injected controller retrieves study-paper and returns a complete typed report. The model-visible original_sources and actual evaluator arguments both contain the whole recovered packet kohaku:study-paper:s1:p1:s1.

The proof selects the numeric model fact and cites the recovered original assertion as a support_fact. evaluate_source_bound checks the recovered quote “Benchmark X evaluates Model A.” through scientific.evaluate_proof/fact_value. The output answer is 6 parameters with citation IDs model-paper and study-paper.

The full capture is [current_recovered_verifier.json](test_receipts/current_recovered_verifier.json). Its recovery is an injected controller fixture. Step 03's historical U-net/LIDC experiment retains its PARTIAL status.

## Negative and changed-attempt examples

A completion citing semantic_evidence_navigation as evidence receives Unknown original source ID on both attempts. The existing fallback remains unverified_native_fallback. [current_wrong_source_verifier.json](test_receipts/current_wrong_source_verifier.json) contains actual evaluator arguments and errors.

The hardening suite also removes the recovered packet from evaluator input and observes rejection of the otherwise accepted proof. On a changed second-attempt source identity, the semantic prompt omits stale navigation and removes the orphan recovered packet from the shared evaluator list. The existing candidate operand profile continues to reject unresolved native fallback. Diagnostic prompt bytes equal actual completion prompt bytes for both OFF and ON.
