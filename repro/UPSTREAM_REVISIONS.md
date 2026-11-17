# Verified upstream revisions

Revisions below were verified with bounded git rev-parse during packaging. Existing checkouts were preserved.

| Upstream | Verified revision | Sanitized URL | License evidence |
| --- | --- | --- | --- |
| TAT-QA | 870accc41953dcde885aabeb963d94aabdc0fbc3 | https://github.com/NExTplusplus/TAT-QA | LICENSE |
| FinQA | 0f16e2867befa6840783e58be38c9efb9229d742 | https://github.com/czyssrs/FinQA | LICENSE |
| crag | de7c2961ae624a1483a138c5798e1f6d0c4fb0e0 | https://github.com/HuskyInSalt/CRAG | UNVERIFIED |
| hipporag | d5c8329422e0a0b834a15874545cb6a74b4f9b26 | https://github.com/OSU-NLP-Group/HippoRAG | LICENSE |
| ircot | 3c1820f698eea5eeddb4fba3c56b64c961e063e4 | https://github.com/StonyBrookNLP/ircot | LICENSE |
| kohakurag | f3d27c8d24616b75508795766355632640979e5b | https://github.com/Kohaku-Lab/KohakuRAG | {'text': 'Apache-2.0'} |
| openscholar | 0e9b8fb912273d3dae39e593da86e4f6d3bf8de1 | https://github.com/AkariAsai/OpenScholar | LICENSE |
| paperqa | c692d0dfeac4a0296599f7fe21a253a58b7ac12a | https://github.com/Future-House/paper-qa | LICENSE |
| s2g_rag | a891e5652a8521e4ddbea1fa76771ff6819819e7 | https://github.com/nianaaa/S2G-RAG | UNVERIFIED |
| sure_rag | fa9ec380d32eb9092512a8d00f906828b036b0fb | https://github.com/mouwumou/SURE-RAG | LICENSE |

[UPSTREAM_REVISIONS.json](UPSTREAM_REVISIONS.json) records restoration locations. Missing license evidence is UNVERIFIED and grants no redistribution permission.

GPU154's KohakuRAG/PaperQA references are symlinks into historical outputs. The symlinks and full checkouts are excluded. Restore real pinned directories at references/upstream/kohakurag and references/upstream/paperqa when needed.

Two exact helper files are bundled under third_party/TAT-QA and third_party/FinQA with their original MIT licenses after inspecting the grants and attribution. Their hashes match wattbot/upstream_mechanisms.py. The helper restorer creates only missing sibling files and refuses conflicts.

Other upstreams receive version/restoration records without vendoring. KohakuRAG's project metadata declares Apache-2.0. The canonical architecture, revision checks and provider routing were preserved.
