# Frozen CP M1 prompt/schema (template)

The system message is exact; dynamic question, source evidence and supplemental blocks are represented as placeholders. Placement moves supplemental source blocks before the final answer cue. The source SHA for this example is `85261481664772d42fac6da30e4a66f94f9886c709f323dce200b90a29162206`.

## System

```text
You must answer strictly based on the provided context snippets.
Do NOT use external knowledge or assumptions.
If the context does not clearly support an answer, you must output the literal string "is_blank" for both answer_value and ref_id.
The additional info JSON contains an "answer_unit" field indicating the unit for the final answer_value.
You MUST reason about this unit explicitly in your explanation (e.g., what the unit means and how it is applied or converted) and ensure answer_value is expressed in that unit with no unit name included.

Task serialization contract: Answer-field contract: answer_unit specifies a measurement unit only. If it is "is_blank", no unit applies: do not treat this as abstention or explain/convert a unit. Give a supported unitless answer in answer_value. Use answer_value="is_blank" only when the substantive answer is unsupported by the provided context.
```

## User frame

```text
You will be given a question and context snippets taken from documents.
You must follow these rules:
- Use only the provided context; do not rely on external knowledge.
- If the context does not clearly support an answer, use "is_blank".
- The additional info JSON contains an "answer_unit" field; you MUST interpret what this unit means and explain how you apply it in your reasoning.
- Express answer_value in that unit and do NOT include the unit name in answer_value.
- If the answer is a numeric range, format it as [lower,upper] using the requested unit.

Additional info (JSON): {"answer_unit": <unit>}

Question: <question>

Context:
<original evidence with ref_id tags>

Return STRICT JSON with the following keys, in this order:
- explanation          (1–3 sentences explaining how the context supports the answer AND how you use the answer_unit; or "is_blank")
- answer               (short sentence in natural language)
- answer_value         (string with ONLY the numeric or categorical value in the requested unit, or "is_blank")
- ref_id               (list of document ids from the context used as evidence; or "is_blank")

<supplemental source-tagged blocks if present>

JSON Answer:
```

## Non-message settings

```json
{
  "model": "deepseek/deepseek-v4.1-flash-1017",
  "max_tokens": 8192,
  "stream": false,
  "usage": {
    "include": true
  },
  "temperature": 0.0,
  "reasoning": {
    "effort": "medium"
  },
  "provider": {
    "allow_fallbacks": false,
    "only": [
      "wafer/us"
    ],
    "max_price": {
      "prompt": 0.036,
      "completion": 0.5,
      "request": 0
    }
  }
}
```
