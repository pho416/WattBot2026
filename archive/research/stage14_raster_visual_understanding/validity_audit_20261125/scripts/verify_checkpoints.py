"""Independently re-hash cached checkpoint files against UPSTREAM_CHECKPOINT_METADATA.json (audit only)."""
import hashlib, json, sys
from pathlib import Path
RUN = Path(sys.argv[1]); OUT = Path(sys.argv[2]); MODELS = Path("/tmp/wattbot-stage14.VJejE4/models")
meta = json.loads((RUN / "UPSTREAM_CHECKPOINT_METADATA.json").read_text()); pins = json.loads((RUN / "MODEL_REVISION_PINS.json").read_text())
report = {}
for arm in ("R1", "R2", "R3"):
    d = MODELS / arm / pins[arm]["revision"]; rows = []
    for item in meta[arm]["files"]:
        name = item["rfilename"]; p = d / name
        if not p.exists():
            rows.append({"file": name, "status": "absent_in_cache (excluded by fetch.py)" if name in ("README.md", ".gitattributes") else "MISSING"}); continue
        data_hash = hashlib.sha256(); blob = hashlib.sha1(f"blob {p.stat().st_size}\0".encode())
        with p.open("rb") as h:
            for chunk in iter(lambda: h.read(1 << 24), b""):
                data_hash.update(chunk); blob.update(chunk)
        ok = data_hash.hexdigest() == item["lfs"]["sha256"] if "lfs" in item else blob.hexdigest() == item["blobId"]
        rows.append({"file": name, "bytes": p.stat().st_size, "expected_bytes": item["size"], "digest_match": ok})
    extra = sorted(x.name for x in d.iterdir() if x.name not in {i["rfilename"] for i in meta[arm]["files"]})
    report[arm] = {"revision": pins[arm]["revision"], "files": rows, "extra_local_files": extra,
                   "all_present_match": all(r.get("digest_match") for r in rows if "digest_match" in r) and not any(r.get("status") == "MISSING" for r in rows)}
    print(arm, report[arm]["all_present_match"], extra, flush=True)
OUT.write_text(json.dumps(report, indent=1))
