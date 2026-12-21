# Exact independent prompt additions

Each block is inserted after the existing user-message reasoning rules and immediately before the existing `Additional info (JSON):` marker. Arm A is exactly the saved frozen CP request. No blocks are combined. Deleting the one inserted block reconstructs the original user message byte-for-byte, including question, source tags, evidence order, pre-cue placement and JSON schema. The system and all other request fields are unchanged.

## M1_S

```text
When multiple sources or numerical values appear relevant, distinguish differences in entity, metric, measurement scope, population, time period, methodology, and experimental conditions.

If materially different combinations of evidence could answer the question, compare the complete interpretations supported by those combinations before selecting the final answer.

Prioritize the interpretation that best satisfies the explicit requirements of the original question and is supported by the source evidence. Among otherwise comparable interpretations, prefer the one requiring fewer unsupported assumptions.

Do not silently introduce measurement restrictions, mix incompatible operands, or assume that similar numerical values describe the same quantity.

The existence of competing interpretations alone does not imply insufficient evidence. Apply the existing answerability and abstention rules to the interpretation best supported by the question and evidence.

Use the normal native reasoning process when no meaningful ambiguity exists.
```

## M1_C

```text
Select references based on the evidence that directly supports the final answer.

For numerical or multi-document answers, include the sources supporting each necessary operand, relationship, or factual claim.

Prefer direct original evidence when it is present, relevant, and actually supports the selected interpretation.

Do not include references based on topical relevance alone. Retain independently useful corroborating evidence and sources supporting distinct parts of the answer.

Never cite a source absent from the supplied evidence, and do not replace a supporting secondary source with an uninspected primary source.

Preserve the existing native answer and citation format.
```

## M1_N

```text
Match the numerical value to the statistical quantity actually requested, distinguishing range endpoints, means, medians, extrema, and other reported statistics.

Distinguish reported values from independently derived values, and rounded or approximate values from more precise source-reported values, whether presented in prose or tables.

Follow any precision explicitly requested by the question. Otherwise, preserve the precision of the source value that most directly represents the requested quantity.

Do not introduce unsupported precision, unnecessary rounding, or substitute a different statistical quantity merely because its numerical value is similar.

Do not impose a universal preference for tables, prose, or higher numerical precision.
```
