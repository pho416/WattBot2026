# Third-party notices

WattBot2026's own code is MIT-licensed (see `LICENSE`). This file lists code,
data and tools from other people that the repository includes, adapts or
depends on, with their licenses. Pinned commits for every upstream are in
`docs/UPSTREAM.md`.

## Competition scorer: `Score.py`

`Score.py` at the repository root is the official WattBot 2026 scorer, kept
byte-for-byte unchanged (SHA-256
`73f3099ae1e680f71abddc5be8a6fd462c693ad021289acf3022f261c7edd5c4`) so that
local scores match the leaderboard metric. It was written by the competition
organizers and remains theirs; it is not covered by this repository's MIT
license. If the competition rules do not allow redistribution, delete it and
download it from the competition page instead. The competition data
(`train_QA.csv`, `test_Q.csv`) is not included.

## wattbot-2026 (BensonAnalyst)

Source: https://github.com/BensonAnalyst/wattbot-2026, pinned at
`78d552437c33b8ee351b2e1e5cc06a67e02849d4` (`docs/upstream/ref_repos_manifest.json`).
Prior work for the same competition, consulted as a reference; its MIT notice
has been carried in this repository since commit `d228af9`. License: MIT.

```
MIT License

Copyright (c) 2026 Benson Pang

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## evirag-bench (EviRAG)

Source: https://github.com/amethystani/evirag-bench, pinned at
`1ee7e4ab9a9ebc3cfd26c55993e27657ae93dee6`. Its E5 answer strategies, graph
and retrieval roles were ported into the answer stage (`wattbot/cp_evirag_*`,
`repro/cp_runtime/*regen*`). License: MIT, Copyright (c) 2026 Animesh Mishra,
Krishang Sharma, Sonia Khetarpaul. The MIT permission and warranty terms
reproduced above apply with that copyright notice.

## KohakuRAG

Source: https://github.com/Kohaku-Lab/KohakuRAG, pinned at
`f3d27c8d24616b75508795766355632640979e5b`. Used as the retrieval and indexing
library: `kohakurag` is imported, and `scripts/setup_env.sh` clones it; none of
its code is copied into this repository. The upstream repository has no
LICENSE file, so no redistribution license is granted, and this repository
does not redistribute it.

## Source-native research helpers

WattBot executes only hash-pinned pure functions from the local MIT repositories:

- TAT-QA, commit 870accc41953dcde885aabeb963d94aabdc0fbc3:
  `get_continuous_tag_slots`, Copyright (c) 2021 Fengbin Zhu.
- FinQA, commit 0f16e2867befa6840783e58be38c9efb9229d742:
  `remove_space` and `table_row_to_text`, Copyright (c) 2021 Zhiyu Chen.

The MIT permission and warranty terms reproduced above also apply to these
helpers, with the respective copyright notices above. Original complete LICENSE
files remain in each research repository. No trained TAGOP/FinQA models or PoT
generated-code interpreter are represented as integrated components.
