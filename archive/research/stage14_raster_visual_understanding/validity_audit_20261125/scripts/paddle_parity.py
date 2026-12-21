"""Test A/B: PP-Chart2Table official-example and precision parity (audit only). Usage: python paddle_parity.py {fp16|fp32} OUT.jsonl"""
import hashlib, json, os, sys, time
from pathlib import Path
AUDIT = Path(__file__).resolve().parents[1]
ROOT = AUDIT.parents[3]
MODEL = Path("/tmp/wattbot-stage14.VJejE4/models/R3/c3b56301c8bd63a82bcc602927e0f797d9f38096")
os.environ["PADDLE_PDX_CACHE_HOME"] = str(AUDIT / "experiments/paddlex-cache-audit")
os.environ["PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK"] = "True"
mode, out = sys.argv[1], Path(sys.argv[2])
import paddlex.inference.models.doc_vlm.predictor as P
if mode == "fp32":
    P.is_bfloat16_available = lambda device: False
    P.is_float16_available = lambda device: False
import paddle
from paddleocr import ChartParsing
device = "cpu" if mode == "cpu" else "gpu:0"
paddle.set_device(device)
model = ChartParsing(model_name="PP-Chart2Table", model_dir=str(MODEL), device=device)
dtype = model.paddlex_predictor.dtype
auth = {r["figure_id"]: r for r in json.loads((ROOT / "outputs/research/stage14_raster_visual_understanding/stage14_20261125/AUTHENTICATED_INPUTS.json").read_text())}
items = [("OFFICIAL_EXAMPLE", AUDIT / "experiments/inputs/official/pp_chart2table_example.png")]
subset = ("P08", "P04", "P07", "q511", "N03")
if len(sys.argv) > 3 and sys.argv[3] == "all18":  # full corrected rerun of every extraction-benchmark request
    items, subset = [], [f for f, r in auth.items() if r["is_extraction_benchmark"]]
items += [(f, ROOT / auth[f]["relative_image"]) for f in subset]
with out.open("w") as h:
    for fid, path in items:
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if fid in auth:
            assert digest == auth[fid]["image_sha256"], fid
        t = time.perf_counter()
        res = model.predict(input={"image": str(path)}, batch_size=1)
        r = res[0]
        text = r["result"] if "result" in r else r.json["res"]["result"]
        rec = {"figure_id": fid, "mode": mode, "dtype": dtype, "device": device, "image_sha256": digest,
               "seconds": time.perf_counter() - t, "result": text}
        h.write(json.dumps(rec, ensure_ascii=False) + "\n"); h.flush()
        print(fid, mode, dtype, round(rec["seconds"], 1), repr(text[:120]), flush=True)
