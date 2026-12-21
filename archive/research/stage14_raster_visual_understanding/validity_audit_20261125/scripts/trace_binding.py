"""Read-only trace of series names and binding outcomes per arm and figure (audit only)."""
import json
from pathlib import Path
from repro.stage13.raster_eval import SPEC
from repro.stage14 import evaluate as E
RUN = E.DEFAULT_RUN
det = json.loads((RUN / "NUMERICAL_MATCH_DETAILS.json").read_text())
arch = [r for r in E.records(E.STAGE13 / "RASTER_EXTRACTION_RESULTS.jsonl") if r["method"] == "deplot"]
raws = {"R0": {r["figure_id"]: r for r in arch}}
for arm, f in E.RAW_FILES.items():
    raws[arm] = {}
    for r in E.records(RUN / f):
        if r.get("task", "table") in ("evidence", "table"):
            raws[arm][r["figure_id"]] = r
out = {}
for fid in SPEC:
    if fid == "q511": continue
    for arm in ("R0", "R1", "R2", "R3"):
        r = raws[arm].get(fid)
        if r is None or r.get("status", "ok") != "ok":
            print(fid, arm, "NO_OUTPUT"); continue
        if arm in ("R1", "R2"):
            res = E.answer(r["output_text"]); series = [E.obj(s) for s in E.items(res.get("series"))]
        else:
            text = r.get("output_text") if arm == "R0" else E.obj(r["structured_result"]).get("res", {}).get("result", "")
            series = E.table_series(text)
        names = [s.get("name") for s in series]
        d = det.get(arm, {}).get(fid, {})
        oc = [p["outcome"][0] for p in d.get("points", [])]
        print(fid, arm, "refs=", list(SPEC[fid]["series"]), "| emitted=", names[:8], "| bound=", d.get("named_series"), "| outcomes=", "".join(oc))
