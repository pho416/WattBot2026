"""Resume downloads of the official files listed in the Stage 14 checkpoint audit."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha1
from pathlib import Path
import subprocess

from repro.stage14.inputs import DEFAULT_RUN, read, sha

EXCLUDE = {".gitattributes", "README.md"}


def fetch_one(base_url, revision, directory, item):
    name = item["rfilename"]
    if Path(name).name != name:
        raise ValueError(f"Unexpected checkpoint path: {name}")
    target = directory / name
    partial = target.with_suffix(target.suffix + ".partial")
    if target.is_file() and target.stat().st_size == item["size"]:
        candidate = target
    else:
        candidate = partial
        if not partial.is_file() or partial.stat().st_size != item["size"]:
            subprocess.run(["curl", "--fail", "--silent", "--show-error", "--location", "--retry", "3",
                            "--connect-timeout", "20", "--max-time", "1800", "--continue-at", "-",
                            "--output", str(partial), f"{base_url}/resolve/{revision}/{name}"], check=True)
    if candidate.stat().st_size != item["size"]:
        raise ValueError(f"Unexpected size: {candidate}")
    if "lfs" in item:
        valid = sha(candidate) == item["lfs"]["sha256"]
    else:
        data = candidate.read_bytes()
        valid = sha1(f"blob {len(data)}\0".encode() + data).hexdigest() == item["blobId"]
    if not valid:
        raise ValueError(f"Checkpoint digest mismatch: {candidate}")
    if candidate != target:
        candidate.replace(target)
    print(target, flush=True)


def fetch(out, cache, arms, workers):
    pins = read(out / "MODEL_REVISION_PINS.json")
    records = read(out / "UPSTREAM_CHECKPOINT_METADATA.json")
    with ThreadPoolExecutor(max_workers=workers) as executor:
        jobs = []
        for arm in arms:
            pin, verified = pins[arm], records[arm]
            revision = pin["revision"]
            url = f"https://huggingface.co/{pin['model']}"
            if verified["verified_revision"] != revision or verified["repository"] != url:
                raise ValueError(f"Checkpoint metadata mismatch: {arm}")
            directory = cache / arm / revision
            directory.mkdir(parents=True, exist_ok=True)
            for item in verified["files"]:
                if item["rfilename"] not in EXCLUDE:
                    jobs.append(executor.submit(fetch_one, url, revision, directory, item))
        for job in jobs:
            job.result()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arms", nargs="+", choices=["R1", "R2", "R3"])
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--out", type=Path, default=DEFAULT_RUN)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    fetch(args.out, args.cache, args.arms, args.workers)
