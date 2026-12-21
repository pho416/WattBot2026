"""PP-Chart2Table FP32 tables for a frozen image list (question-independent). Usage: python -I paddle_tables.py QUESTIONS.json SET OUT.jsonl"""
import hashlib, json, os, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parents[1]; ROOT = HERE.parents[3]
os.environ["PADDLE_PDX_CACHE_HOME"] = str(HERE / "experiments/paddlex-cache"); os.environ["PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK"] = "True"
import paddlex.inference.models.doc_vlm.predictor as P
P.is_bfloat16_available = lambda d: False; P.is_float16_available = lambda d: False   # FP32 (audit H7)
import paddle
from paddleocr import ChartParsing
paddle.set_device("gpu:0")
m = ChartParsing(model_name="PP-Chart2Table", model_dir="/tmp/wattbot-stage14.VJejE4/models/R3/c3b56301c8bd63a82bcc602927e0f797d9f38096", device="gpu:0")
assert m.paddlex_predictor.dtype == "float32"
qs = json.loads(Path(sys.argv[1]).read_text())[sys.argv[2]]
imgs = {}
for q in qs.values(): imgs[q["fig"]] = (q["image"], q["image_sha256"])
with open(sys.argv[3], "w") as h:
    for fig, (rel, sha) in imgs.items():
        p = ROOT / rel; assert hashlib.sha256(p.read_bytes()).hexdigest() == sha, fig
        t = time.perf_counter(); r = m.predict(input={"image": str(p)}, batch_size=1)[0]
        rec = {"fig": fig, "image_sha256": sha, "dtype": "float32", "seconds": time.perf_counter() - t, "table": r["result"]}
        h.write(json.dumps(rec, ensure_ascii=False) + "\n"); h.flush(); print(fig, round(rec["seconds"], 1), repr(rec["table"][:100]), flush=True)
