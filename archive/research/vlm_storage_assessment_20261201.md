# Visual-runtime storage assessment (read-only; nothing deleted/moved; downloads paused 2026-12-01)

## Quota: UNKNOWN
`quota -u/-g -s` returns nothing on the NFSv4 mount (10.206.3.12:/mmlab_students); `repquota` exists but needs root; no quota docs found in the repo
or /etc/motd. Only filesystem free space is known (below). Ask the admin for the real user/group limits before large writes.

## Capacity
| location | fs | size | used | avail | inodes |
|---|---|---|---|---|---|
| /mmlab_students (shared NFS, many users) | nfs4 | 170T | 97T (57%) | 74T | 59% used |
| / = /tmp = /var/tmp = /home (local) | ext4 sda5 | 1.8T | 1.6T (93%) | 121G | 10% used |
| /scratch | does not exist | | | | |
/tmp is NOT separate: it is the nearly full local root disk shared with every user of this host. No documented tmp/large-download policy was found.

## My footprint (utrg-tribc, apparent size, incl. hidden): ~40 GB
WattBot2026 11G (outputs 3.9G, GPU154_Update 2.6G, data 1.9G, .venv 1.7G CPU torch) | wattbot_external 7.9G (stage14_rafr 4.0G reranker, stage14_gave 3.0G ChartDete/V6, vlm_runtime 0.9G partial)
| conda_envs 7.7G | .cache 3.5G (pip 3.4G) | .vscode-mobile 2.1G | .code-server 1.7G | digiface_unpacked 1.6G | conda_pkgs 1.5G | Do-An-Khau-trang 1.2G | codex_runtime 0.84G.
Possibly redundant (not touched): .cache/pip 3.4G, WattBot2026_GPU154_Update 2.6G (install archive), my own failed partials /tmp/wattbot-vlm 1.6G.
Existing CUDA torch: none (.venv and conda_envs/wattbot2026 are torch 2.9.1+cpu). Other users' Qwen files under /mnt/mmlab2024nas/anhndt (Qwen3-VL-2B-Instruct only) are not our pins and not authorized; no central model cache found.

## Allocation proposal
| asset | now | size now | remaining | recommended location | why | projected usage |
|---|---|---|---|---|---|---|
| Qwen3.5-9B c2022362… (4 shards) | wattbot_external/vlm_runtime/models/R1/<rev> (4 resumable .incomplete files) | 0.88 GB | ~18.4 GB of 19.31 GB | same (NAS) | persistent across resets, large sequential files are fast on NFS, no /tmp impact; HF writes .incomplete then renames so no doubling | NAS +19.3 GB (≈59 GB total of mine); local 0 |
| Qwen3-VL-Reranker-2B 4bd860ac… | wattbot_external/stage14_rafr/hf_cache (valid, reused) | 4.0 GB | 0 | unchanged | already present; no duplicate | +0 |
| venv-vlm (torch 2.7.1+cu118, transformers 5.3.0) | partial /tmp/wattbot-vlm (aborted) | 0.02 GB venv + 1.6 GB scratch | est. 5–6 GB installed (estimate, unmeasured) | choice needed: (a) local /tmp: fast, ~6 GB (~9 GB peak with wheel cache; use --no-cache-dir) of the 121 G free, lost on reset, recreated by setup; (b) NAS: persistent but pip took >10 min for pip upgrade alone (many small files) | decide after review; (b) costs NAS quota (unknown) | (a) local +6–9 GB temporary; (b) NAS +6 GB |
| pip cache / TMPDIR | /tmp/wattbot-vlm/{pip-cache,tmp} 1.6 GB | | | disable cache; delete after install | avoid duplicates | 0 |
Peak if venv local and weights on NAS: NAS +18.4 GB now, local ≤9 GB transient. Estimates for venv size are unverified.

## State: downloads paused (processes killed; partials kept: 4 .incomplete shard files 0.88 GB). Resume = rerun `visual_setup install --skip-venv`.
