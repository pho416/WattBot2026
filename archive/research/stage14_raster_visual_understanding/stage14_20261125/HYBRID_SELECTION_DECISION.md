# Visual evidence selection checkpoint

**PP-Chart2Table is excluded from the current pipeline.** Across ten independent positive figures and 74 annotated points, Paddle recovered two points and both were already recovered by Qwen. The measured additional numerical recall was 0/74. Paddle emitted 149 unsupported chart-value claims across three of five non-chart controls, and it recovered neither q511 legend identity. Its raw results, resource measurements and diagnostics remain in the report.

ChartVerse screening is in progress. Select the strongest feasible VLM from the completed independent comparison, considering useful evidence, source fidelity, rejection, structured output reliability and resource use across the frozen benchmark. Use q511 and P03 for failure diagnosis.

The next experiment compares the selected VLM's raw saved claims with one validator at a time, then combines only individually justified checks. The proposed C0–C4 arms check legend identity, numerical consistency and relation scope. Each accepted claim requires source grounding. Review the paired metrics and cost in `NEXT_VALIDATION_EXPERIMENT.md`.

Paddle, additional VLMs, general-purpose OCR and geometry stay outside the pilot. Consider a targeted technique only when the pilot documents a specific failure that the source checks cannot resolve. This checkpoint covers independent screening and experiment design before any retrieval integration.
