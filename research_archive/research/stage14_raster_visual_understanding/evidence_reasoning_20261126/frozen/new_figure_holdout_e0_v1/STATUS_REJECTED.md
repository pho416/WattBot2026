# Candidate holdout rejected before inference

Do not score or run this item set as an independent holdout. Before any new candidate prediction, an exact source-hash audit found all six figures in `stage14_20261125/R1_QWEN_RAW_PREDICTIONS.jsonl` under Qwen arm R1, task `classification`; the same figures also appear in the R2 ChartVerse classification log. Therefore the items are not unseen to the selected Qwen checkpoint. The question/tolerance design is preserved for audit only. No new-holdout answer or evidence predictions were generated from this file.
