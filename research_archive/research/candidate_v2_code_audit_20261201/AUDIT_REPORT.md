# Candidate v2 deep code, prompt and ledger audit

No API calls or inference were made; cumulative committed spend reconciles to **$0.647068157**. Audit is limited to q009, q176 and q171 and their saved records. No production or prior output files were changed.

## 1. Findings summary

- **BUG — standalone trigger can ignore nested grounding.** `consensus_policy.py:225–239` uses only the separate `grounding` argument, ignoring `response["grounding"]`; e.g. a response with two `ref_id`s and embedded `{status: "na_blanked", kept: []}` triggers incorrectly when no argument is passed. The preprod q171 runner explicitly passes grounding, so this did not distort its recorded case.
- **BUG — Layer 2 helper swallows transport/guard exceptions.** `layer2_runner.py:18–19` catches all `Exception`. The runner notices receipt status `error` and stops at `run_verify.py:49`, but a caller that treats returned original as normal can continue despite budget, timeout or uncertain billing. The current q171 call settled normally.
- **RISK — answer-grounding is lexical, model verdict is not independent.** `layer2_runner.py:15–16` turns the same model’s proposed verdict into the trusted callback; `citation_lock.py` applies normalized token overlap, not entailment, for claims and quotes. The q171 replay is reproducible but does not authenticate semantic truth.
- **RISK — budget is not globally synchronized.** `harness.py:21,72–89` hardcodes prior $0.641726817 (now $0.647068157), accepts an arbitrary new ledger, and lacks cross-process locking. Reuse without reconciliation or concurrent runners can undercount spend; no evidence of this happening in the audited sequential run.
- **RISK — local input ceiling is not provider-enforced.** `harness.py:76–81,94` estimates M1 tokenizer +2,048 before dispatch, then checks actual provider prompt tokens only after settlement. A different tokenizer or framing can exceed the assumed cost reservation before detection.
- **RISK — tolerant matching and exact categorical semantics.** `consensus_policy.py:14–52,75–85` accepts scalar scientific notation but commas and `%` remain categorical; casing and trailing punctuation remain significant, while leading/trailing whitespace and blank casing normalize. Greedy complete-link depends on order; a near value eligible for two clusters goes to the first. Floating-point boundaries and non-finite `tol` are not rejected. Zero matches only zero.
- **RISK — citation trigger may infer grounding from ungrounded `ref_id`.** `consensus_policy.py:230–239` falls back to raw parsed refs when no grounding supplied; malformed lists fail closed, repeated IDs deduplicate, but strings in `grounding.kept` are accepted even though the declared contract calls it a list. Nested `parsed`/`grounded` wrappers supported by `extract_grounded_citations` are not used by the trigger.
- **DRIFT — prompt and cache.** v2 adds four instructions to the baseline system prompt; frozen user messages are byte-identical. Higher prefix-cache hits and shorter completions explain q176 prices, not a cheaper model or fewer calls. Baseline historical provider records may have request hashes rather than complete request bodies; detailed verification limitations follow.
- **CLEAN — audited q009/q176 outputs.** All ten raw responses are strict JSON, finish `stop`, reparse exactly to the saved frozen parser output and preserve expected seed order. No tolerant JSON repair was needed in these ten responses; this does not prove the model’s reasoning is correct.
- **CLEAN — q171 case.** Packet, compact payload, parsed proposal, and offline lock replay reproduce the ledger. Non-citation decoded values are unchanged. Byte-level literal checks are reported below rather than assuming whole JSON byte identity.

## 2. Request parity and cost

| Run | Model | Route/provider | temperature | top_p | max_tokens | reasoning | Other body fields |
|---|---|---|---|---|---:|---|---|
| Baseline frozen | `deepseek/deepseek-v4.1-flash-1017` | `{"allow_fallbacks": false, "only": ["wafer/us"], "max_price": {"prompt": 0.036, "completion": 0.5, "request": 0}}` | 0.0 | absent | 8192 | `{"effort": "medium"}` | `{"stream": false, "usage": {"include": true}}` |
| SCREEN_A | `deepseek/deepseek-v4.1-flash-1017` | `{"allow_fallbacks": false, "only": ["wafer/us"], "max_price": {"prompt": 0.036, "completion": 0.5, "request": 0}}` | 0.0 | absent | 8192 | `{"effort": "medium"}` | `{"stream": false, "usage": {"include": true}}` |
| V2_STABILITY | `deepseek/deepseek-v4.1-flash-1017` | `{"allow_fallbacks": false, "only": ["wafer/us"], "max_price": {"prompt": 0.036, "completion": 0.5, "request": 0}}` | 0.0 | absent | 8192 | `{"effort": "medium"}` | `{"stream": false, "usage": {"include": true}}` |
| PREPROD_VERIFY | `deepseek/deepseek-v4.1-flash-1017` | `{"allow_fallbacks": false, "only": ["wafer/us"], "max_price": {"prompt": 0.036, "completion": 0.5, "request": 0}}` | 0.0 | absent | 8192 | `{"effort": "medium"}` | `{"stream": false, "usage": {"include": true}}` |

PREPROD q171 Layer 2 uses a distinct verifier system/user packet and `max_tokens=4096`; it is not comparable to the frozen CP generation request. `top_p` is absent in every shown request; server defaults are not recorded. For q176 there is no SCREEN_A generation; its v2 sample 1 is from V2_STABILITY. q171 has SCREEN_A and PREPROD Layer 2, but no V2_STABILITY generation.

### Message hashes and byte identity

| QID | Run / sample | System SHA-256 | User SHA-256 | Roles | Whole request equals expected v2 |
|---|---|---|---|---|
| q009 | Frozen baseline | `c53ce70a785db2495989989d0a94d209cb68785882ae86768327d4d562137018` | `6f1c14f318ddf940032246273089a3a106b66fe5fb1f2964c0796e0eee994e46` | `['system', 'user']` | baseline |
| q009 | SCREEN_A #1 | `78dc922cbc51563eb921211202ba3b54fcbe5ec7ebcd27c853d45957ac5b25f9` | `6f1c14f318ddf940032246273089a3a106b66fe5fb1f2964c0796e0eee994e46` | `['system', 'user']` | yes |
| q009 | V2_STABILITY #2 | `78dc922cbc51563eb921211202ba3b54fcbe5ec7ebcd27c853d45957ac5b25f9` | `6f1c14f318ddf940032246273089a3a106b66fe5fb1f2964c0796e0eee994e46` | `['system', 'user']` | yes |
| q009 | V2_STABILITY #3 | `78dc922cbc51563eb921211202ba3b54fcbe5ec7ebcd27c853d45957ac5b25f9` | `6f1c14f318ddf940032246273089a3a106b66fe5fb1f2964c0796e0eee994e46` | `['system', 'user']` | yes |
| q009 | PREPROD_VERIFY #4 | `78dc922cbc51563eb921211202ba3b54fcbe5ec7ebcd27c853d45957ac5b25f9` | `6f1c14f318ddf940032246273089a3a106b66fe5fb1f2964c0796e0eee994e46` | `['system', 'user']` | yes |
| q009 | PREPROD_VERIFY #5 | `78dc922cbc51563eb921211202ba3b54fcbe5ec7ebcd27c853d45957ac5b25f9` | `6f1c14f318ddf940032246273089a3a106b66fe5fb1f2964c0796e0eee994e46` | `['system', 'user']` | yes |
| q176 | Frozen baseline | `c53ce70a785db2495989989d0a94d209cb68785882ae86768327d4d562137018` | `362bfdf1ff7f4f79eaf27526f946c32e096daf7350ce0902fa57907fad5100cf` | `['system', 'user']` | baseline |
| q176 | V2_STABILITY #1 | `78dc922cbc51563eb921211202ba3b54fcbe5ec7ebcd27c853d45957ac5b25f9` | `362bfdf1ff7f4f79eaf27526f946c32e096daf7350ce0902fa57907fad5100cf` | `['system', 'user']` | yes |
| q176 | PREPROD_VERIFY #2 | `78dc922cbc51563eb921211202ba3b54fcbe5ec7ebcd27c853d45957ac5b25f9` | `362bfdf1ff7f4f79eaf27526f946c32e096daf7350ce0902fa57907fad5100cf` | `['system', 'user']` | yes |
| q176 | PREPROD_VERIFY #3 | `78dc922cbc51563eb921211202ba3b54fcbe5ec7ebcd27c853d45957ac5b25f9` | `362bfdf1ff7f4f79eaf27526f946c32e096daf7350ce0902fa57907fad5100cf` | `['system', 'user']` | yes |
| q176 | PREPROD_VERIFY #4 | `78dc922cbc51563eb921211202ba3b54fcbe5ec7ebcd27c853d45957ac5b25f9` | `362bfdf1ff7f4f79eaf27526f946c32e096daf7350ce0902fa57907fad5100cf` | `['system', 'user']` | yes |
| q176 | PREPROD_VERIFY #5 | `78dc922cbc51563eb921211202ba3b54fcbe5ec7ebcd27c853d45957ac5b25f9` | `362bfdf1ff7f4f79eaf27526f946c32e096daf7350ce0902fa57907fad5100cf` | `['system', 'user']` | yes |

All per-question v2 requests above are byte-identical message content and equal to the reconstructed frozen request plus v2 system addendum. The frozen user hash matches the v2 user hash for each question. No q009/q176 v2 context, role, formatting or body-field drift was found. Different QIDs naturally have different user hashes.

Historical selected sample records contain hashes or source pointers, not universally full logged request bodies. The table labels their parameters as the frozen request specification; where the original response record carries a request hash, it is checked below rather than silently treating it as a logged body.

| QID | Baseline sample | Source request hash | Frozen canonical hash | Match |
|---|---:|---|---|---|
| q009 | 1 | `d60bf18837f6a9adcefc72e7952ed79c138ffbff07ae5e677b6dba0802c60b48` | `d60bf18837f6a9adcefc72e7952ed79c138ffbff07ae5e677b6dba0802c60b48` | yes |
| q009 | 2 | `d60bf18837f6a9adcefc72e7952ed79c138ffbff07ae5e677b6dba0802c60b48` | `d60bf18837f6a9adcefc72e7952ed79c138ffbff07ae5e677b6dba0802c60b48` | yes |
| q009 | 3 | `d60bf18837f6a9adcefc72e7952ed79c138ffbff07ae5e677b6dba0802c60b48` | `d60bf18837f6a9adcefc72e7952ed79c138ffbff07ae5e677b6dba0802c60b48` | yes |
| q009 | 4 | `d60bf18837f6a9adcefc72e7952ed79c138ffbff07ae5e677b6dba0802c60b48` | `d60bf18837f6a9adcefc72e7952ed79c138ffbff07ae5e677b6dba0802c60b48` | yes |
| q009 | 5 | `d60bf18837f6a9adcefc72e7952ed79c138ffbff07ae5e677b6dba0802c60b48` | `d60bf18837f6a9adcefc72e7952ed79c138ffbff07ae5e677b6dba0802c60b48` | yes |
| q176 | 1 | `8cac331aa8852c7a795fbd5165c232deb3285b4313efd8111ff632717f26c39a` | `8cac331aa8852c7a795fbd5165c232deb3285b4313efd8111ff632717f26c39a` | yes |
| q176 | 2 | `8cac331aa8852c7a795fbd5165c232deb3285b4313efd8111ff632717f26c39a` | `8cac331aa8852c7a795fbd5165c232deb3285b4313efd8111ff632717f26c39a` | yes |
| q176 | 3 | `8cac331aa8852c7a795fbd5165c232deb3285b4313efd8111ff632717f26c39a` | `8cac331aa8852c7a795fbd5165c232deb3285b4313efd8111ff632717f26c39a` | yes |
| q176 | 4 | `8cac331aa8852c7a795fbd5165c232deb3285b4313efd8111ff632717f26c39a` | `8cac331aa8852c7a795fbd5165c232deb3285b4313efd8111ff632717f26c39a` | yes |
| q176 | 5 | `8cac331aa8852c7a795fbd5165c232deb3285b4313efd8111ff632717f26c39a` | `8cac331aa8852c7a795fbd5165c232deb3285b4313efd8111ff632717f26c39a` | yes |
| q171 | 1 | `3a867ed836f81698a9b2471d8f6bb442465c52b84165d70a448b95fa7f6557c4` | `3a867ed836f81698a9b2471d8f6bb442465c52b84165d70a448b95fa7f6557c4` | yes |
| q171 | 2 | `3a867ed836f81698a9b2471d8f6bb442465c52b84165d70a448b95fa7f6557c4` | `3a867ed836f81698a9b2471d8f6bb442465c52b84165d70a448b95fa7f6557c4` | yes |
| q171 | 3 | `3a867ed836f81698a9b2471d8f6bb442465c52b84165d70a448b95fa7f6557c4` | `3a867ed836f81698a9b2471d8f6bb442465c52b84165d70a448b95fa7f6557c4` | yes |
| q171 | 4 | `3a867ed836f81698a9b2471d8f6bb442465c52b84165d70a448b95fa7f6557c4` | `3a867ed836f81698a9b2471d8f6bb442465c52b84165d70a448b95fa7f6557c4` | yes |
| q171 | 5 | `3a867ed836f81698a9b2471d8f6bb442465c52b84165d70a448b95fa7f6557c4` | `3a867ed836f81698a9b2471d8f6bb442465c52b84165d70a448b95fa7f6557c4` | yes |

### Provider usage and cost: v2 five-sample pools

| QID | sample / run | prompt | cached | completion | reasoning tokens | provider cost USD | finish |
|---|---|---:|---:|---:|---:|---:|---|
| q009 | 1 / SCREEN_A | 26361 | 512 | 1068 | 921 | 0.001469684 | stop |
| q009 | 2 / V2_STABILITY | 26361 | 26240 | 1540 | 1417 | 0.001036756 | stop |
| q009 | 3 / V2_STABILITY | 26361 | 26240 | 1054 | 926 | 0.000793756 | stop |
| q009 | 4 / PREPROD_VERIFY | 26361 | 26240 | 1521 | 1353 | 0.001027256 | stop |
| q009 | 5 / PREPROD_VERIFY | 26361 | 26240 | 764 | 605 | 0.000648756 | stop |
| q176 | 1 / V2_STABILITY | 24556 | 0 | 379 | 273 | 0.001073516 | stop |
| q176 | 2 / PREPROD_VERIFY | 24556 | 24448 | 412 | 300 | 0.000454368 | stop |
| q176 | 3 / PREPROD_VERIFY | 24556 | 24448 | 346 | 232 | 0.000421368 | stop |
| q176 | 4 / PREPROD_VERIFY | 24556 | 24448 | 358 | 243 | 0.000427368 | stop |
| q176 | 5 / PREPROD_VERIFY | 24556 | 24448 | 402 | 291 | 0.000449368 | stop |

### Historical baseline usage

| QID | sample | prompt | cached | completion | reasoning tokens | provider cost USD |
|---|---:|---:|---:|---:|---:|---:|
| q009 | 1 | 26184 | 256 | 1015 | 863 | 0.001443468 |
| q009 | 2 | 26184 | 26112 | 1308 | 1143 | 0.000917712 |
| q009 | 3 | 26184 | 0 | 1433 | 1273 | 0.001659124 |
| q009 | 4 | 26184 | 0 | 1118 | 958 | 0.001501624 |
| q009 | 5 | 26184 | 0 | 666 | 517 | 0.001275624 |
| q176 | 1 | 24379 | 0 | 593 | 476 | 0.001174144 |
| q176 | 2 | 24379 | 24320 | 264 | 173 | 0.000377324 |
| q176 | 3 | 24379 | 256 | 331 | 214 | 0.001036488 |
| q176 | 4 | 24379 | 0 | 448 | 337 | 0.001101644 |
| q176 | 5 | 24379 | 24320 | 434 | 326 | 0.000462324 |
| q171 | 1 | 19773 | 0 | 227 | 110 | 0.000825328 |
| q171 | 2 | 19773 | 256 | 293 | 173 | 0.000851672 |
| q171 | 3 | 19773 | 19712 | 304 | 184 | 0.000351316 |
| q171 | 4 | 19773 | 19712 | 253 | 133 | 0.000325816 |
| q171 | 5 | 19773 | 19712 | 276 | 151 | 0.000337316 |

q176 sample 1 had 24556 prompt tokens, 0 cached, and 379 completion tokens: provider prompt cost $0.000884016 + completion $0.0001895 = $0.001073516. Sample 2 had 24556 prompt tokens, 24448 cached, and 412 completion tokens: prompt $0.000248368 + completion $0.000206 = $0.000454368. Samples 3–5 have the same cached prompt count; samples 3 and 4 have shorter completions than sample 1, while samples 2 and 5 have longer completions. The prompt savings are $0.000635648; completion differs separately. Reasoning tokens are included in completion tokens, not an additional billed token count here. Cached prompt tokens do not prove response caching or independent sampling.

## 3. Exact prompt diff

```diff
--- frozen-baseline-system
+++ scope-v2-system
@@ -4,4 +4,10 @@
 The additional info JSON contains an "answer_unit" field indicating the unit for the final answer_value.
 You MUST reason about this unit explicitly in your explanation (e.g., what the unit means and how it is applied or converted) and ensure answer_value is expressed in that unit with no unit name included.
 
-Task serialization contract: Answer-field contract: answer_unit specifies a measurement unit only. If it is "is_blank", no unit applies: do not treat this as abstention or explain/convert a unit. Give a supported unitless answer in answer_value. Use answer_value="is_blank" only when the substantive answer is unsupported by the provided context.+Task serialization contract: Answer-field contract: answer_unit specifies a measurement unit only. If it is "is_blank", no unit applies: do not treat this as abstention or explain/convert a unit. Give a supported unitless answer in answer_value. Use answer_value="is_blank" only when the substantive answer is unsupported by the provided context.
+
+Scope and citation discipline:
+- Match the requested entity/population, metric and statistical role (e.g., mean vs. range bound), inclusion/exclusion boundaries, and timeframe. If an early candidate states an explicit exclusion or scope mismatch, scan remaining passages and tables before committing.
+- Prefer a directly reported figure that matches the requested metric and unit rather than recomputing an unstated decimal from auxiliary inputs; compute only when derivation or unit conversion is required.
+- Differently scoped measurements are not contradictions, and an unstated detail in an otherwise direct passage is not a conflict. Abstain ("is_blank") only when essential support is missing.
+- Cite visible sources that supply used claims, operands, or original measurements reused in the derivation; exclude sources that only share a topic or number under an incompatible scope. Preserve the exact existing JSON contract without adding fields.
```

The baseline system message is an unchanged prefix; the addendum is appended once. Numeric q009 and `answer_unit="is_blank"` q176 have the same baseline and v2 system hashes, and the transform has no question-specific branch. Frozen user rules remain byte-identical, including numeric-range format and output fields. The system’s baseline serialization contract clarifies that an `is_blank` unit is unitless, while the unchanged user text still asks to explain how the unit is applied; this pre-existing tension can confuse unitless cases. No baseline rule is dropped or reordered in bytes; semantic weakening cannot be ruled out from text alone. Neither baseline nor addendum explicitly requires the shortest answer phrase. The addendum adds interpretation and source-selection instructions and can affect answer/citation behavior.

## 4. Verbatim outputs and parser audit

The raw JSON below is verbatim provider content. Lengths count logged reasoning characters, not tokens. Full hidden reasoning text is not reproduced; the explanation fields are the model’s supplied explanations.

### q009 sample 4

Finish `stop`; strict JSON parse succeeded; logged reasoning characters: 4743.

```json
{
  "explanation": "The context states GPT-3 training consumed 1.29 GWh of electricity. It also gives an average U.S. household benchmark: 70 billion kWh was comparable to about 6.7 million average U.S. households, implying about 10,448 kWh per household-year. Dividing 1.29 GWh (1,290,000 kWh) by 10,448 kWh/household-year gives about 123.5 household-years, where household-years means the equivalent annual electricity use of one average U.S. household.",
  "answer": "Training GPT-3 consumes about 123.5 U.S. household-years of electricity.",
  "answer_value": "123.5",
  "ref_id": ["chen2025grid", "shehabi2024"]
}
```

### q009 sample 5

Finish `stop`; strict JSON parse succeeded; logged reasoning characters: 2263.

```json
{
  "explanation": "The context states GPT-3 training consumed 1.29 GWh, and another snippet states average single-family U.S. homes use 10,000–11,000 kWh per year. Interpreting household-years as the annual electricity use of one U.S. household, 1.29 GWh = 1,290,000 kWh divided by 10,000–11,000 kWh/household-year gives about 117–129 household-years.",
  "answer": "Training GPT-3's estimated 1.29 GWh equals about 117–129 U.S. household-years.",
  "answer_value": "[117,129]",
  "ref_id": ["chen2025grid", "wpf2026"]
}
```

### q176 sample 1

Finish `stop`; strict JSON parse succeeded; logged reasoning characters: 1498.

```json
{
  "explanation": "The context states that limited availability of energy-reporting data reduces transparency and accountability, thereby weakening the potential for public oversight and market responses. The answer_unit is \"is_blank\", so no measurement unit applies and the answer is a categorical phrase.",
  "answer": "Limited availability of energy-reporting data weakens public oversight and market responses by reducing transparency and accountability.",
  "answer_value": "public oversight and market responses",
  "ref_id": ["ebert2024"]
}
```

### q176 sample 2

Finish `stop`; strict JSON parse succeeded; logged reasoning characters: 1681.

```json
{
  "explanation": "The context states that limited availability of mandated energy-consumption data reduces transparency and accountability, weakening public oversight and market responses. The answer_unit is \"is_blank\", so no measurement unit applies and the answer is a categorical description.",
  "answer": "Limited availability of energy-reporting data weakens transparency and accountability, and the potential for public oversight and market responses.",
  "answer_value": "transparency and accountability, and public oversight and market responses",
  "ref_id": ["ebert2024"]
}
```

### q176 sample 3

Finish `stop`; strict JSON parse succeeded; logged reasoning characters: 1261.

```json
{
  "explanation": "The context states that limited availability of energy-reporting data reduces transparency and accountability, thereby weakening the potential for public oversight and market responses. The answer_unit is \"is_blank\", so no measurement unit applies and the answer is given as a unitless categorical phrase.",
  "answer": "Limited availability of energy-reporting data weakens transparency and accountability, and thereby the potential for public oversight and market responses.",
  "answer_value": "public oversight and market responses",
  "ref_id": ["ebert2024"]
}
```

### q176 sample 4

Finish `stop`; strict JSON parse succeeded; logged reasoning characters: 1326.

```json
{
  "explanation": "The context states that limited availability of energy-reporting data significantly reduces transparency and accountability, thereby weakening public oversight and market responses. The answer_unit is \"is_blank\", so no measurement unit applies and the answer is given as a categorical phrase.",
  "answer": "Limited availability of energy-reporting data weakens transparency and accountability, and the potential for public oversight and market responses.",
  "answer_value": "transparency and accountability, and public oversight and market responses",
  "ref_id": ["ebert2024"]
}
```

### q176 sample 5

Finish `stop`; strict JSON parse succeeded; logged reasoning characters: 1432.

```json
{
  "explanation": "The context states that limited availability of mandated energy-consumption data reduces transparency and accountability, weakening public oversight and market responses. The answer_unit is \"is_blank\", so no measurement unit applies; the answer is a qualitative description rather than a numeric value.",
  "answer": "Limited availability of energy-reporting data weakens transparency and accountability, thereby reducing the potential for public oversight and market responses.",
  "answer_value": "transparency and accountability",
  "ref_id": ["ebert2024"]
}
```

All ten samples (#1–#5 for each question) were re-parsed with `parse_native_answer(..., deterministic_v2=True)`, with the exact frozen question and unit. Every parsed object matched the ledger; all raw bodies passed Python strict `json.loads`, so fence stripping, balanced-object extraction and tolerant malformed-JSON repair were not required. Seeded values/explanations/citations match their source records and requested order. The two q009 completion calls and four q176 completion calls have their logged sample indices in order.

### q171 Layer 2 packet, proposal and byte checks

Reconstructed compact packet equals the JSON user payload: **yes**; system equals `CITATION_VERIFIER_SYSTEM`: **yes**; occurrence IDs and source IDs reproduced by the current helpers. Proposal parser and `apply_citation_proposal` offline replay reproduce the recorded output and receipt exactly. Proposal/receipt:

```json
{
  "proposal": {
    "operations": [
      {
        "operation": "KEEP",
        "source_id": "agl2025"
      },
      {
        "operation": "REMOVE",
        "source_id": "glc2025",
        "claim": "register with the state above 100,000 gallons per day",
        "evidence": {
          "occurrence": 40,
          "quote": "Only water use data from facilities that withdraw more than 100,000 gallons per day (or 380,000 liters per day) averaged over a 30-day period"
        },
        "justification": "glc2025 occurrence 40 describes a regional database reporting trigger for withdrawals averaged over a 30-day period, not the state registration threshold for daily withdrawal capacity; this is an incompatible entity and measurement scope relative to the locked claim."
      }
    ]
  },
  "verdicts": [
    {
      "operation": "KEEP",
      "source_id": "agl2025",
      "verdict": "SUPPORTED"
    },
    {
      "operation": "REMOVE",
      "source_id": "glc2025",
      "verdict": "UNSUPPORTED"
    }
  ],
  "receipt": {
    "changed": true,
    "status": "applied",
    "operations": [
      {
        "operation": "KEEP",
        "source_id": "agl2025"
      },
      {
        "operation": "REMOVE",
        "source_id": "glc2025",
        "verdict": "UNSUPPORTED"
      }
    ],
    "rejected_operations": []
  }
}
```

Non-citation decoded object values are identical: **yes**. Individual raw JSON literal-byte equality (not entire response bytes): `{'explanation': True, 'answer': True, 'answer_value': True}`. The whole JSON response is reserialized and therefore is not byte-identical as a document; the citation field deliberately changes. Parsed answer, answer_value and explanation also match the saved before/after evaluations. Raw request format includes the original answer and explanation inside the compact verifier packet, with 4,096 max output tokens; its system/user differ intentionally from the frozen CP request.

## 5. Module-by-module audit

- `experiments/model_probe_v1/consensus_policy.py:14–27`: `1e-15` and negatives parse, but comma-formatted numbers and `%` do not; floats can lose precision at very large magnitude. `:30–52` strips outer whitespace and normalizes blank aliases but not case or punctuation for categories, and `tol=NaN` is not rejected. `:66–157` complete-link is order-dependent and five-way no-quorum fallback is earliest sample, not plurality; this is the documented policy. `:225–239` ignores embedded grounding and is not consistent with the separate helper at `:199–222`; cite counts without a supplied grounding receipt are not verified as grounded.
- `experiments/model_probe_v1/layer2_runner.py:6–19`: no host-side trigger or budget guard inside helper; caller must provide both. Exceptions are swallowed into error receipts; check receipt and transport’s ledger. It does not itself verify route/model/usage, input identity or answer lock when `apply_citation_proposal` returns; it relies on the called lock and external transport. Retries are not implemented.
- `experiments/model_probe_v1/harness.py:17–21,72–100`: archive hash and exposed-cohort check help scope, but prior is stale and no global ledger lock exists; cache-write and pricing overrides are checked in endpoint routine, while model capability compatibility and actual input bounds remain runtime risks. Full provider response is saved after settlement, with `uncertain` on transport/identity failures. `--live` is an isolated probe, not production parity.
- `outputs/research/candidate_v2_preprod_verify_20261201/run_verify.py:19–20,26–50`: seeds are assembled from saved artifacts; q009 order is asserted, while q176 depends on selecting the first matching saved row. Per-call reservation and durable settlement are present; no physical retry. The runner does not itself hash all seed artifacts or detect repeated response IDs, so freshness and source provenance are not fully asserted. Layer 2 uses a 4,096-token request but reserves the more conservative 8,192-token amount. Its q171 invariance assertion covers three fields; the lock’s broader non-citation checks provide additional protection.
- `experiments/m1_scope_and_citation_v1/scope_prompt_v2.py:10–19`: opt-in deep copy and append preserves the baseline body; repeated application would duplicate the addendum because there is no idempotence guard. The original baseline contains a unitless serialization clarification in the system and a generic unit-explanation instruction in the user message, so preserve and evaluate their interaction.
- `repro/m1_scn/replay_adaptive_e5.py` uses exact answer-value voting; candidate tolerance and Layer 2 are isolated experimental additions. No claim is made that they are wired to actual production. The provider can apply implicit defaults for absent `top_p`; only explicit request fields were compared.
