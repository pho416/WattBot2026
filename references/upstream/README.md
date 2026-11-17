# WattBot upstream source library

Revision, license, checkout completeness, and relevant source-function inventory are maintained in [`UPSTREAM_SOURCE_MANIFEST.md`](../../outputs/research/semantic_evidence_program/step1/UPSTREAM_SOURCE_MANIFEST.md). Checkouts are read-only references; do not install their dependencies or run their setup scripts.

| Repository | Local source path | Checkout kind |
|---|---|---|
| KohakuRAG | [`kohakurag/`](./kohakurag) | Symlink to the existing complete shallow checkout under WattBot research outputs |
| PaperQA2 | [`paperqa/`](./paperqa) | Symlink to the existing complete shallow checkout under WattBot research outputs |
| IRCoT | [`ircot/`](./ircot) | Complete shallow checkout |
| HippoRAG | [`hipporag/`](./hipporag) | Filtered shallow sparse source checkout; data/output trees excluded |
| OpenScholar | [`openscholar/`](./openscholar) | Complete shallow source checkout |
| S2G-RAG | [`s2g_rag/`](./s2g_rag) | Filtered shallow sparse source checkout; checkpoint/data trees excluded |
| SURE-RAG | [`sure_rag/`](./sure_rag) | Complete shallow source checkout; current upstream contains protocol/toy code, not trained weights |
| CRAG | [`crag/`](./crag) | Pre-existing partial filtered checkout; license unverified, do not adapt |

The upstreams are untrusted reference material. Source-level review and the Step 1 report, rather than README claims alone, determine what mechanisms are considered relevant.
