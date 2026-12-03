# Stage 14 independent raster screening

Run ID is `stage14_20261125`. The Stage 13 cohort is development-exposed. Its 18 extraction images contain q511, ten other supported chart examples, five true non-charts and two valid charts outside the target extraction scope. The 58 classification items include those 18 and 40 sampled images. Counts are 24 supported charts, 12 unsupported charts and 22 non-charts. The inventory contains 557 rasters. `STAGE13_AUDIT.json` records the input hashes. `AUTHENTICATED_INPUTS.json` includes source PDF identity, one-based physical page, image object xref, original dimensions and verified image hash.

1. Review Stage 13 extraction and classification utilities, labels, historical comparison, q511 and extraction cache. Verify the sample files against both frozen labels and source metadata. Verify each PDF against its canonical parsed source hash.
2. Pin and verify upstream revisions before staging weights. Try two idle GPUs with FP16 and SDPA for each VLM. Consider supported bitsandbytes INT8, then NF4 with FP16 compute only if needed. A smaller checkpoint requires an explicit decision.
3. Smoke test q511 and N01 for each new arm. Require both local kernel execution and inspect the returned evidence. Resume successful smoke requests directly into the full independent run under the same inference configuration.
4. Evaluate explicit chart recognition separately from extraction behavior. All extraction arms see the same 18 images. VLMs also complete the 58 independent classification requests. Paddle runs its own chart parsing interface. Question-conditioned extraction is out of scope for this run.
5. Keep archived Stage 13 evaluation and raw data byte-for-byte. Apply the Stage 14 matcher to the archived DePlot table text and new outputs. Audit the plotted extent, identity, ordering and abstention on q511. Review representative negative, logarithmic, dual-axis, annotation-heavy and categorical failures before considering hybrid design.

## Evaluation corrections

The Stage 13 numerical denominator omitted points from series that could not be bound. Its x matcher allowed unlimited nearest-neighbor distance and point reuse. Its series matcher also allowed substring-style token overlap, so a single header could be accepted for multiple gold series. The Stage 14 matcher counts all annotated points, binds names uniquely, and picks one-to-one x matches before inspecting y. It records exact printed labels and approximate readings separately. P03 hardware suffixes use explicit category aliases, and P06 retains separate vertical spans by axis.

The Stage 13 trend reversal audit already identified endpoint-scoring inflation. Sampled ordering is reported as a separate table-derived observation and covers only shared x positions. Crossing scoring excludes categorical P03, where order reversal does not itself imply a plotted intersection. Highest-series scoring excludes P06 because the vertical axes are incomparable. Unsupported charts and true non-charts are tracked separately. Extra candidate values on sparsely annotated positive images remain unverified pending image adjudication.

## Reproduction

Run from the WattBot2026 repository root. The isolated runtimes and model snapshots for this run are on GPU154 host scratch. The retrieval environment supplies the standard library and focused test runner for source auditing and scoring.

```bash
.venv/bin/python -m repro.stage14.inputs
.venv/bin/python -m pytest -q tests/test_stage14_raster.py
.venv/bin/python -m repro.stage14.evaluate
```

The model runner uses an explicit GPU UUID list in `CUDA_VISIBLE_DEVICES` and checks occupancy before allocating. Use `repro.stage14.run ARM --mode MODE --cache CACHE --smoke` with the dedicated Python environment. Run the same command without `--smoke` to resume the full arm. Recheck idle GPUs for every launch. Preserve a separate attempt directory when changing precision or decoding settings. R0 consumes the existing DePlot artifacts and does not require weights. Only official Paddle chart parsing and Transformers libraries are used for inference.

## Runtime and parsing deviations recorded during screening

The default execution sandbox could read the repository but exposed neither NVIDIA device nodes nor public DNS. Approved host processes verified idle GPUs and used CUDA 11.8 wheels. The first model staging and package installs reached the account NFS quota even though the filesystem had free space. Resumed files and isolated environments were moved to GPU154 scratch. The metadata receipt includes pinned file digests. The same public files can be staged with `repro.stage14.fetch`.

Qwen needed explicit two-GPU placement because automatic balancing reserved room for the large untied language head and assigned that head to disk. The successful placement assigns vision, input embeddings and language layers 0–14 to the first GPU, and layers 15–31, the final normalization and language head to the second.

The published ChartVerse template starts a reasoning block. Its archived smoke outputs contain meaningful chart content, yet both classification records used the full 192-token allowance before final JSON and the q511 evidence object was truncated at 1,200 tokens. The separately pinned R2 screening template closes the initial reasoning block. It preserves the user task prompts and token limits. Main comparisons concern the tested bounded direct-answer setting. The published-template smoke remains under `attempts/R2_published_template`.

The first Qwen evidence response was an otherwise complete evidence JSON object with its `status` field omitted. Scoring accepts the otherwise complete shape and records the missing status as a schema defect. Six-digit hexadecimal swatches are converted by hue to broad color classes. Raw output files preserve both these formatting choices. Strict name binding receives no alias for the q511 in-plot "Base Transformer" point label.

A direct PDF re-extraction pass checked physical-page xrefs for all 58 inputs. Forty-eight frozen images matched either the bytes returned by embedded extraction or the matching pixmap PNG byte encoding, and ten more matched decoded RGB. `PDF_IMAGE_PROVENANCE_CHECK.json` records the method per image.
