# Local reproduction on Windows 11 with WSL2

## Verification labels

VERIFIED ON GPU154 identifies actual packaging checks. VERIFIED ON LOCAL is reserved for a separate machine and currently has no completed entries. NOT YET VERIFIED identifies unexecuted instructions. REQUIRES EXTERNAL ASSETS identifies Level B/C prerequisites. BLOCKED BY NFS identifies the historical Step 05 interruption.

This preservation checkpoint retains historical scientific results. Packaging smoke does not recertify the unfinished pipeline.

## 1. Install and inspect WSL2

NOT YET VERIFIED on the target Windows machine. Run in administrator PowerShell, then complete the Ubuntu user setup and required restart.

~~~powershell
wsl --install
wsl --list --verbose
~~~

Use a WSL2 distribution for Linux native packages and the Linux signal/deadline harness. Keep the clone inside the Linux home filesystem. [Microsoft WSL installation](https://learn.microsoft.com/en-us/windows/wsl/install)

## 2. Clone and select the checkpoint

NOT YET VERIFIED on Windows/WSL2. Authenticate through an approved local credential helper or SSH setup for the private repository. Keep credentials outside Git.

~~~bash
mkdir -p ~/research
cd ~/research
git -c core.autocrlf=false clone https://github.com/pho416/WattBot2026.git
cd WattBot2026
git config --local core.autocrlf false
git switch main
git rev-parse HEAD
git status --short
~~~

The preferred target is main through a non-force fast-forward. If the publication result identifies a checkpoint branch, select that branch. Record the exact published SHA.

NOT YET VERIFIED on the target machine. Replace the placeholder with the exact publication result.

~~~bash
CHECKPOINT_SHA='<published-checkpoint-sha>'
git show --no-patch --format=fuller "$CHECKPOINT_SHA"
git checkout --detach "$CHECKPOINT_SHA"
test "$(git rev-parse HEAD)" = "$CHECKPOINT_SHA"
~~~

The clone retains inherited legacy files absent from the GPU154 working tree because their preexisting deletions were excluded. Use the explicit current test selection below.

## 3. Create the Linux environment

NOT YET VERIFIED on Windows/WSL2. Use an approved Linux Conda installation inside WSL. The portable candidate uses Python 3.11.18 and CPU Torch. [Conda environment management](https://docs.conda.io/projects/conda/en/latest/user-guide/tasks/manage-environments.html)

~~~bash
cd repro
conda env create -f environment-linux.yml
conda activate wattbot2026-repro
cd ..
python -m pip install --no-deps -e .
~~~

The existing project requirements file also requests an ONNX extra. The portable candidate records direct runtime/test versions. Optional package installation requires review. The sanitized pip freeze is an audit record.

NOT YET VERIFIED alternative for compatible Linux x86_64. This restores the Conda foundation and then the separately recorded runtime candidate.

~~~bash
conda create -n wattbot2026-exact --file repro/conda-explicit-linux.txt
conda activate wattbot2026-exact
python -m pip install -r repro/requirements-repro.txt
python -m pip install --no-deps -e .
~~~

requirements-minimal.txt is a proposed Level A subset. Its clean-environment sufficiency remains unverified. ABI compatibility, native libraries and wheel availability require destination checks.

## 4. Verify included artifacts and safe imports

VERIFIED ON GPU154 with the dedicated interpreter. Execution on a separate target remains NOT YET VERIFIED.

~~~bash
python -B repro/scripts/verify_environment.py --imports
python -B repro/scripts/verify_artifacts.py
python -B repro/scripts/restore_upstream_helpers.py
~~~

Safe imports cover contracts, question requirements and evidence chains. Model packages are inspected by distribution metadata.

NOT YET VERIFIED installation action on a fresh clone. The bundled MIT source hashes match wattbot/upstream_mechanisms.py. This command creates missing sibling files and refuses to replace differing existing files.

~~~bash
python -B repro/scripts/restore_upstream_helpers.py --install
~~~

The required sibling layout is research/ containing WattBot2026/ and research_upstream/TAT-QA/ plus research_upstream/FinQA/. The exact helper files and original licenses are bundled under repro/third_party/. Full upstream/model repositories remain external.

## 5. Level A smoke and injected comparison

VERIFIED ON GPU154. Three existing deterministic contract, notation and OFF-ordering tests passed with network effects blocked.

~~~bash
python -B repro/scripts/run_safe_offline_tests.py --suite smoke
~~~

The harness adds test-only liveness timers and independent deadlines, disables cacheprovider and blocks IPv4/IPv6 connect/sendto effects. It does not establish the absence of every asynchronous liveness problem.

NOT YET VERIFIED on a fresh target. After restoring the pure helpers, capture four injected proof-request modes.

~~~bash
python -B repro/scripts/run_safe_offline_tests.py --suite four-mode > four-mode-local.json
~~~

The existing answer/refine_native fixtures inject completions. This comparison does not measure live accuracy. The historical Step 04 generator requires its original session-start snapshots, so use this portable wrapper for a new injected capture.

## 6. Restore Level B assets

REQUIRES EXTERNAL ASSETS. Follow EXTERNAL_ASSETS.json and DATA_AND_INDEX_MANIFEST.md. Restore authorized original sources or independently verified backup files. GPU154 did not inspect or alter E:\GPU154_Export. Its current Step 05 source coverage is unverified.

Restore PDFs under data/papers/, parse outputs under data/processed/, sparse artifacts under indexes/bm25/, and the native database under outputs/research/backbone_duel_20261114/kohaku_index/. Restore Jina/Hugging Face assets under the recorded data/phase2/models/hf_native layout. Historical saved-source fixtures are also required for the full selection.

REQUIRES EXTERNAL ASSETS. After restoration on healthy storage, explicitly opt into external hashing. This may read the entire native database.

~~~bash
python -B repro/scripts/verify_artifacts.py --external
~~~

## 7. Restore full pinned upstreams

REQUIRES EXTERNAL ASSETS. UPSTREAM_REVISIONS.json supplies source URLs and revisions. Restore KohakuRAG as a real directory instead of GPU154's output-directory symlink.

~~~bash
git clone https://github.com/Kohaku-Lab/KohakuRAG.git references/upstream/kohakurag
git -C references/upstream/kohakurag checkout --detach f3d27c8d24616b75508795766355632640979e5b
git -C references/upstream/kohakurag rev-parse HEAD
~~~

Review upstream licenses before use or redistribution. This restores source only. Optional research references have separate revision records. The bundled MIT helpers provide Level A row rendering/span grouping without full training/model repositories.

## 8. Later focused and full research validation

REQUIRES EXTERNAL ASSETS and NOT YET VERIFIED for the current checkpoint. These commands belong to a later instructed Step 05 continuation after restoration and I/O checks.

~~~bash
python -B repro/scripts/run_safe_offline_tests.py --suite focused --allow-external-assets
python -B repro/scripts/run_safe_offline_tests.py --suite full --allow-external-assets
~~~

TEST_SELECTION.json lists the exact current test files. Pending operational/replay cases remain selected and may fail. Legacy tests already deleted on GPU154 are excluded explicitly. Later new tests require an updated selection/manifest.

Saved-source tests read data and historical output fixtures excluded for size, privacy or redistribution uncertainty. A passing Level A smoke does not establish Level B completeness. Optional litellm/paperqa imports produced six historical skips. No dependencies were installed during packaging.

## 9. Level C and continuity

REQUIRES EXTERNAL ASSETS and separate explicit provider/model/budget authorization. The checkpoint retains existing feature flags and provider defaults. Credentials, generative weights and new inference authorization are external. General semantic planning, semantic recovery progression and live accuracy remain unmeasured.

BLOCKED BY NFS is the historical Step 05 status. Resume from outputs/research/semantic_evidence_program/step5/SESSION_HANDOFF.md only under a later user instruction. Complete its operational, canonical, ablation and full-regression gates. Step 03 remains PARTIAL and Step 06 remains NOT STARTED.

## Packaging provenance

GPU154 checks used /mmlab_students/storageStudents/nguyenvd/utrg-tribc/conda_envs/wattbot2026/bin/python. New helpers derive their root from their own file paths. Historical paths remain provenance. Existing legacy CLI/path defaults must be configured to restored local assets before operational use.
