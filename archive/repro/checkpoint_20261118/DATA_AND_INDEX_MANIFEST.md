# External data and index restoration

[EXTERNAL_ASSETS.json](EXTERNAL_ASSETS.json) is the machine-readable manifest. Corpus PDFs, parsed source data, indexes, model caches, protected labels and historical prediction campaigns remain external.

## Corpus and structures

The original PDF directory contains 122 files totaling 318931345 bytes by metadata. PDFs were not rehashed during packaging. Expected document hashes, where present, refer to the external parse manifest. The small parse manifest itself was freshly hashed.

The chunks file is 15772455 bytes and was not rehashed under the NFS constraint. The BM25 manifest was freshly hashed. Restore complete matching sparse/structured artifacts together with source manifests.

## Native backbone

The canonical native.db is 458162176 bytes. Its historical SHA-256 is 3ce039bb8c166f3aa5c306135197d10b2b5dd277b651976801b20ff3e54edc14. Packaging did not rehash it. The small native manifest was freshly hashed. The active KohakuRAG revision remains f3d27c8d24616b75508795766355632640979e5b.

Restore the immutable original database. Existing production/recovery code uses temporary working copies for the upstream store.

## Source-bearing receipts and integration fixtures

PDF text/table receipts require external restoration because redistribution authorization was not established here. These include Step 02 saved_kohaku_explicit_relation.json and Step 03 real source/table receipts. Selected synthetic controller and four-mode fixtures are included.

The complete research selection also reads permitted historical outputs under round2b_paired_pilot, round2e2_paid_pilot and e2e_evidence_wiring_fix, plus split/metadata manifests. Restore original authorized identities at the exact test paths. Protected benchmark labels are excluded.

## Models, licenses and storage

Jina and native Hugging Face dynamic-code/model assets are external. Recursive cache sizes/checksums remain UNVERIFIED. Installed model libraries do not establish available generative weights or semantic runtime.

Use authorized original inputs, independent backup files or external storage with checksum verification. Per-document/model/upstream redistribution rights require review. Git LFS, release archives, model uploads, source reprocessing and index rebuilding were outside this preservation operation.

## Windows backup

The reported independent backup is E:\GPU154_Export. Direct access from GPU154 is unverified and was not attempted. Restore selected assets from Windows after checking presence and identity. Preserve that backup independently. Use Git for the latest Step 05 source, which may be absent from the older backup.
