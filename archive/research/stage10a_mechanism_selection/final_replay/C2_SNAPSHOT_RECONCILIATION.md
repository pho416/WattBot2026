# Stage 10A C2 snapshot reconciliation

The authoritative current Stage 10A receipt and the fresh offline regeneration both replay 24 frozen BD requests with zero provider calls and zero label reads. For all 24 questions, the regenerated recovered-request hashes and selected spans match the current authoritative Stage 10A output. Current implementation file hashes match the Stage 10A completion receipt: **yes**.

The parallel audit preserved an earlier output snapshot. Its receipt explicitly records that the Stage 10A output files changed during analysis and that its pinned output hashes differ from the live output hashes. The four recovered-request hash differences are caused by these preserved historical rows selecting spans that the current authoritative run no longer selects; their C0 baseline hashes are identical.

| Question | Earlier selected spans | Earlier growth | Current spans | Current growth | Regeneration |
|---|---|---:|---|---:|---|
| q244 | `luccioni2025c:pdf3:box2` | 1265 | `none` | 0 | current hash/span match: True |
| q286 | `dodge2022:pdf7:box7, arputharaj2025:pdf5:box14` | 1248 | `none` | 0 | current hash/span match: True |
| q478 | `li2025a:pdf5:box11` | 579 | `none` | 0 | current hash/span match: True |
| q568 | `griggs2024:pdf7:box4` | 706 | `none` | 0 | current hash/span match: True |

- q244: old span(s) `luccioni2025c:pdf3:box2` produced hash `80eac139c94ccd8ff41708976e6eaaac83477dd4b16e92403b473539f1b90ffc`; current has no selected span and its hash equals the unchanged baseline `513b9a0528279289a6b08a94a0941bcab5462c0b21869cb5dbc6aafb46e8a3ed`. The current regeneration matched that hash.
- q286: old span(s) `dodge2022:pdf7:box7, arputharaj2025:pdf5:box14` produced hash `b4029c7ba3381194fb4edf1c7a30fc8577c6270ac860dcb3e34a27561aacf773`; current has no selected span and its hash equals the unchanged baseline `0ad1ea52097c627478b0403a24f0b99c3afdb6d0dc37a30d6dc874c43fe21574`. The current regeneration matched that hash.
- q478: old span(s) `li2025a:pdf5:box11` produced hash `bc67a4db1f55dbc11a8c798b373544f7778be2364d003c2f3c40e949748c8004`; current has no selected span and its hash equals the unchanged baseline `dce13d84efea41c56b96ed8936c5db99174aed04ddd165c48e4e9e1cc812e457`. The current regeneration matched that hash.
- q568: old span(s) `griggs2024:pdf7:box4` produced hash `97c3955d94064a17ca3145fe6e9f7a8ab87fbe42e2c3f22597022e3072ff8a5d`; current has no selected span and its hash equals the unchanged baseline `8d89813c2652c3b55255e90d502c545979b46e2cd62ed79cc63b769d62d09428`. The current regeneration matched that hash.

The earlier snapshot lacks an immutable per-run receipt binding its source-candidate files and eligibility inputs to the selected rows. Therefore the exact historical trigger for candidate eligibility changing cannot be proven from the preserved artifacts. Historical rows remain preserved and are excluded from the matched comparison. The immediate source of each four hash change is fully identified above: the earlier appended span(s) versus the current no-span result.
