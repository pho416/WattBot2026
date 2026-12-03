# Clone decision

**EXISTING REPOS SUFFICIENT. New clones: 0.**

The first intervention reuses the existing WattBot traversal and native Kohaku
store APIs. Later scope/header/citation alternatives already have concrete local
TAGOP, FinQA, PaperQA and OpenScholar source. Installing or cloning another
framework would not resolve the current missing-passage bottleneck by itself.

## Actual revision/license checks

- Kohaku active local Git HEAD: `f3d27c8d24616b75508795766355632640979e5b`.
  Apache-2.0 declared in pyproject; root LICENSE absent in this checkout.
  Reuse installed native APIs/traversal, not a new copied upstream code block.
- PaperQA active local Git HEAD: `c692d0dfeac4a0296599f7fe21a253a58b7ac12a`.
  Apache-2.0 root LICENSE read; exact MMR/evidence bodies inspected.
- TAT-QA: `870accc41953dcde885aabeb963d94aabdc0fbc3`, MIT root LICENSE read.
- FinQA: `0f16e2867befa6840783e58be38c9efb9229d742`, MIT root LICENSE read.
- Program-of-Thoughts: `850399c3eff8c37458a9d642c4a98df287f50f3a`, MIT root LICENSE read.
  Its unrestricted executor is not adopted.
- OpenScholar sibling snapshot: concrete scorer source inspected, Apache-2.0
  local root license previously verified. No Git history: previously attributed
  commit is not a newly verified HEAD. No weights/model integration claimed.
- Docling sibling snapshot: concrete
  `docling/models/stages/table_structure/table_structure_model.py::predict_tables`
  source location inspected. MIT source and separately licensed assets; no runtime
  integration claimed. MinerU's additional commercial/attribution terms remain
  as documented in the previous audit, not an unconditional Apache-2.0 assertion.

No network clone, dependency installation, setup script or pretrained-weight
download was performed. Existing source pins and historical research are preserved.
