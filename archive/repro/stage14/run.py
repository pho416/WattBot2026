"""Run one pinned visual model against authenticated images and append raw results."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from hashlib import sha256
from importlib.metadata import version
import fcntl
import json
from math import sqrt
import os
from pathlib import Path
import resource
import subprocess
import tempfile
from threading import Event, Thread
from time import perf_counter, sleep

from repro.stage14.inputs import DEFAULT_RUN, RAW_FILES, ROOT, read, sha, write


@contextmanager
def gpu_memory():
    """Sample this process's CUDA memory, including allocations outside the framework."""
    peak = {}
    stop = Event()

    def sample():
        while not stop.is_set():
            try:
                result = subprocess.run(
                    ["nvidia-smi", "--query-compute-apps=pid,gpu_uuid,used_memory",
                     "--format=csv,noheader,nounits"],
                    capture_output=True, text=True, timeout=5, check=False,
                )
            except subprocess.TimeoutExpired:
                continue
            for line in result.stdout.splitlines():
                fields = [field.strip() for field in line.split(",")]
                if len(fields) == 3 and fields[0] == str(os.getpid()) and fields[2].isdigit():
                    peak[fields[1]] = max(peak.get(fields[1], 0), int(fields[2]))
            stop.wait(0.25)

    thread = Thread(target=sample, daemon=True)
    thread.start()
    try:
        yield peak
    finally:
        stop.set()
        thread.join()


def check_gpus():
    visible = os.environ.get("CUDA_VISIBLE_DEVICES", "").split(",")
    result = subprocess.check_output(
        ["nvidia-smi", "--query-gpu=uuid,memory.used,utilization.gpu",
         "--format=csv,noheader,nounits"], text=True,
    )
    gpus = {}
    for line in result.splitlines():
        uuid, memory, utilization = (value.strip() for value in line.split(","))
        gpus[uuid] = (int(memory), int(utilization))
    occupied = set(subprocess.check_output(
        ["nvidia-smi", "--query-compute-apps=gpu_uuid", "--format=csv,noheader"], text=True,
    ).split())
    if any(uuid in occupied or uuid not in gpus or gpus[uuid][0] > 128 or gpus[uuid][1] > 5 for uuid in visible):
        raise RuntimeError("CUDA_VISIBLE_DEVICES must name idle GPU UUIDs")
    return {uuid: gpus[uuid] for uuid in visible}


def image_size_under_limit(width, height, max_pixels):
    if max_pixels is None or width * height <= max_pixels:
        return width, height
    scale = sqrt(max_pixels / (width * height))
    return max(1, int(width * scale)), max(1, int(height * scale))


def torch_backend(arm, path, mode, direct_template, max_pixels):
    import torch
    from PIL import Image
    from transformers import AutoProcessor, BitsAndBytesConfig
    from transformers import Qwen3_5ForConditionalGeneration, Qwen3VLForConditionalGeneration

    if not torch.cuda.is_available():
        raise RuntimeError("No CUDA devices available to PyTorch")
    for device in range(torch.cuda.device_count()):
        probe = torch.ones((16, 16), dtype=torch.float16, device=f"cuda:{device}")
        if (probe @ probe)[0, 0].item() != 16:
            raise RuntimeError("CUDA FP16 matrix multiplication probe failed")
        torch.cuda.reset_peak_memory_stats(device)
    model_class = Qwen3_5ForConditionalGeneration if arm == "R1" else Qwen3VLForConditionalGeneration
    processor = AutoProcessor.from_pretrained(path, local_files_only=True)
    published_template = processor.chat_template or processor.tokenizer.chat_template
    chat_template = published_template
    if direct_template:
        prefix = r"<|im_start|>assistant\n<think>\n"
        suffix = r"\n</think>\n\n"
        if not isinstance(published_template, str) or published_template.count(prefix) != 1:
            raise ValueError("ChartVerse assistant prefix differs from the pinned template")
        chat_template = published_template.replace(prefix, prefix + suffix)
    options = {"dtype": torch.float16, "attn_implementation": "sdpa", "local_files_only": True}
    if mode == "fp16":
        if torch.cuda.device_count() != 2:
            raise RuntimeError("FP16 screening requires two idle GPUs")
        if arm == "R1":
            # Explicitly place the large untied embedding and language head on separate GPUs.
            placement = {"model.visual": 0, "model.language_model.embed_tokens": 0,
                         "model.language_model.rotary_emb": 0, "model.language_model.norm": 1,
                         "lm_head": 1}
            placement.update({f"model.language_model.layers.{layer}": int(layer >= 15) for layer in range(32)})
            options["device_map"] = placement
        else:
            options.update(device_map="balanced", max_memory={0: "9800MiB", 1: "9800MiB"})
    else:
        options.update(device_map={"": 0}, quantization_config=BitsAndBytesConfig(
            load_in_8bit=mode == "int8", load_in_4bit=mode == "int4",
            bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=torch.float16,
        ))
    model = model_class.from_pretrained(path, **options).eval()
    placement = {name: str(device) for name, device in model.hf_device_map.items()}
    if any(device in {"cpu", "disk"} for device in placement.values()):
        raise RuntimeError(f"GPU-only placement unavailable: {placement}")
    metadata = {
        "device_map": placement, "cuda_build": torch.version.cuda,
        "compute_capability": [torch.cuda.get_device_capability(i) for i in range(torch.cuda.device_count())],
        "attention": "sdpa", "dtype": str(model.dtype),
        "generation_config": model.generation_config.to_dict(),
        "chat_template": chat_template, "published_chat_template": published_template,
        "processor": processor.image_processor.to_dict(),
    }

    def predict(image_path, task):
        with Image.open(image_path) as source:
            image = source.convert("RGB")
        target_size = image_size_under_limit(*image.size, max_pixels)
        if target_size != image.size:
            image = image.resize(target_size, Image.Resampling.BICUBIC)
        messages = [{"role": "user", "content": [
            {"type": "image", "image": image}, {"type": "text", "text": task["prompt"]},
        ]}]
        kwargs = {"enable_thinking": False} if arm == "R1" else {}
        assistant_prefill = task.get("assistant_prefill", "")
        if assistant_prefill:
            messages.append({"role": "assistant", "content": [{"type": "text", "text": assistant_prefill}]})
            kwargs["continue_final_message"] = True
        inputs = processor.apply_chat_template(
            messages, chat_template=chat_template, add_generation_prompt=not assistant_prefill, tokenize=True,
            return_dict=True, return_tensors="pt", **kwargs,
        ).to(model.device)
        with torch.inference_mode():
            result = model.generate(**inputs, do_sample=False, max_new_tokens=task["max_new_tokens"])
        token_ids = result[0, inputs["input_ids"].shape[-1]:].tolist()
        decoded = processor.decode(token_ids, skip_special_tokens=True)
        output = {
            "output_text": assistant_prefill + decoded,
            "output_token_ids": token_ids, "input_tokens": inputs["input_ids"].shape[-1],
            "image_grid_thw": inputs["image_grid_thw"].tolist(),
            "inference_image_px": list(image.size),
            "torch_max_reserved_mib": [torch.cuda.max_memory_reserved(i) / 2**20
                                       for i in range(torch.cuda.device_count())],
        }
        if assistant_prefill:
            output.update(assistant_prefill=assistant_prefill, generated_text=decoded)
        return output

    return predict, metadata


def paddle_backend(path):
    os.environ.setdefault("PADDLE_PDX_CACHE_HOME", str(path.parents[1] / "paddlex-cache"))
    os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")
    import paddle
    from paddleocr import ChartParsing

    if not paddle.is_compiled_with_cuda():
        raise RuntimeError("Paddle does not have CUDA support")
    paddle.set_device("gpu:0")
    if float((paddle.ones((16, 16)) @ paddle.ones((16, 16)))[0, 0].item()) != 16:
        raise RuntimeError("Paddle CUDA matrix multiplication probe failed")
    legacy = version("paddlex").startswith("3.3.") and version("paddleocr") == "3.3.0"
    engine_option = {} if legacy else {"engine": "paddle_dynamic"}
    model = ChartParsing(model_name="PP-Chart2Table", model_dir=str(path), device="gpu:0", **engine_option)

    def predict(image_path, _task):
        results = model.predict(input={"image": str(image_path)}, batch_size=1)
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "result.json"
            if len(results) != 1:
                raise RuntimeError(f"Expected one Paddle result, got {len(results)}")
            results[0].save_to_json(str(target))
            raw = read(target)
        return {"structured_result": raw}

    return predict, {
        "device_map": {"model": paddle.device.get_device()}, "cuda_build": paddle.version.cuda(),
        "engine": "legacy Paddle dynamic" if legacy else "paddle_dynamic",
        "dtype": model.paddlex_predictor.dtype,
        "checkpoint_config": read(path / "config.json"),
        "engine_config": (path / "inference.yml").read_text(encoding="utf-8"),
        "processor": {"images": "RGB", "resize": [1024, 1024], "interpolation": "bicubic",
                      "mean": [0.48145466, 0.4578275, 0.40821073], "std": [0.26862954, 0.26130258, 0.27577711],
                      "internal_task": "Chart to table"},
        "generation_config": {"do_sample": False, "max_new_tokens": 1024,
                              "no_repeat_ngram_size": 20 if legacy else 0},
    }


def run(args):
    out = args.out
    pin = read(out / "MODEL_REVISION_PINS.json")[args.arm]
    base_protocol = out / "EVALUATION_PROTOCOL.json"
    protocol_file = out / f"{args.arm}_EVALUATION_PROTOCOL.json"
    if not protocol_file.exists():
        protocol_file = base_protocol
    protocol = read(protocol_file)
    direct_template = protocol.get("chartverse_template") == "empty_think_prefix"
    protocol_hash = sha(protocol_file)
    recovery = out / "OOM_RECOVERY_PROTOCOL.json"
    max_pixels = read(recovery)["max_input_pixels"] if args.recover_oom else None
    recovery_hash = sha(recovery) if args.recover_oom else None
    path = args.cache / args.arm / pin["revision"]
    if not path.is_dir():
        raise ValueError(f"Missing pinned snapshot: {path}")
    rows = read(out / "AUTHENTICATED_INPUTS.json")
    config = {"mode": args.mode, "revision": pin["revision"], "protocol_sha256": protocol_hash}
    lock = (out / f".{args.arm}.lock").open("w")
    with lock, (out / ".gpu.lock").open("w") as gpu_lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        fcntl.flock(gpu_lock, fcntl.LOCK_EX)
        raw = out / RAW_FILES[args.arm]
        done, oom = set(), set()
        if raw.exists():
            for line in raw.read_text(encoding="utf-8").splitlines():
                record = json.loads(line)
                if record["configuration"] != config:
                    raise ValueError("Use a new run directory for changed inference settings")
                key = record["figure_id"], record["task"]
                if record["status"] == "ok" or not (args.retry_errors or args.recover_oom):
                    done.add(key)
                if "out of memory" in record.get("error", "").casefold():
                    oom.add(key)
        tasks = ["table"] if args.arm == "R3" else ["classification", "evidence"]
        requests = [(row, task) for row in rows for task in tasks
                    if (task == "classification" or row["is_extraction_benchmark"])
                    and (not args.smoke or row["figure_id"] in {"q511", "N01"})
                    and (row["figure_id"], task) not in done
                    and (not args.recover_oom or (row["figure_id"], task) in oom)]
        if not requests:
            return
        for attempt in range(4):
            try:
                idle = check_gpus()
                break
            except RuntimeError:
                if attempt == 3:
                    raise
                sleep(1)
        environment = subprocess.check_output([os.sys.executable, "-m", "pip", "freeze"], text=True).splitlines()
        environment_hash = sha256(json.dumps(environment).encode()).hexdigest()
        runtime_path = out / f"{args.arm}_RUNTIME.json"
        prior = read(runtime_path) if runtime_path.exists() else {}
        if prior and prior.get("environment_sha256") != environment_hash:
            raise ValueError("Use a new run directory for changed package versions")
        started = perf_counter()
        with gpu_memory() as peak:
            predict, metadata = (paddle_backend(path) if args.arm == "R3"
                                 else torch_backend(args.arm, path, args.mode, direct_template, max_pixels))
            cold_seconds = perf_counter() - started
            metadata.update(configuration=config, cold_start_seconds=prior.get("cold_start_seconds", cold_seconds),
                            load_sessions=prior.get("load_sessions", []) + [cold_seconds], packages=environment,
                            environment_sha256=environment_hash, python=os.sys.version, gpu_start=idle)
            with raw.open("a", encoding="utf-8") as handle:
                for row, task in requests:
                    image = ROOT / row["relative_image"]
                    if sha(image) != row["image_sha256"]:
                        raise ValueError(f"Image hash mismatch: {image}")
                    record = {
                        **row, "arm": args.arm, "task": task, "configuration": config,
                        "protocol_id": protocol["id"], "model": pin["model"], "environment_sha256": environment_hash,
                    }
                    if recovery_hash:
                        record["recovery_protocol_sha256"] = recovery_hash
                        record["recovery_input_max_pixels"] = max_pixels
                    began = perf_counter()
                    try:
                        record.update(predict(image, protocol.get(task)))
                        record["status"] = "ok"
                    except Exception as error:
                        record.update(status="failed", error=f"{type(error).__name__}: {error}")
                    record.update(seconds=perf_counter() - began, peak_process_gpu_mib=dict(peak),
                                  process_peak_rss_mib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024)
                    handle.write(json.dumps(record, ensure_ascii=False) + "\n")
                    handle.flush()
                    os.fsync(handle.fileno())
                    peaks = {key: max(prior.get("peak_process_gpu_mib", {}).get(key, 0), value)
                             for key, value in peak.items()}
                    metadata.update(peak_process_gpu_mib={**prior.get("peak_process_gpu_mib", {}), **peaks},
                                    process_peak_rss_mib=max(prior.get("process_peak_rss_mib", 0), record["process_peak_rss_mib"]))
                    write(runtime_path, metadata)
                    print(row["figure_id"], task, record["status"], round(record["seconds"], 2), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arm", choices=RAW_FILES)
    parser.add_argument("--mode", choices=["fp16", "int8", "int4", "paddle"], required=True)
    parser.add_argument("--out", type=Path, default=DEFAULT_RUN)
    parser.add_argument("--cache", type=Path, default=ROOT.parent / "wattbot_external/stage14-model-cache")
    parser.add_argument("--smoke", action="store_true")
    retry = parser.add_mutually_exclusive_group()
    retry.add_argument("--retry-errors", action="store_true")
    retry.add_argument("--recover-oom", action="store_true")
    args = parser.parse_args()
    if (args.arm == "R3") != (args.mode == "paddle"):
        parser.error("Paddle mode applies to R3 only")
    if args.arm == "R3" and args.recover_oom:
        parser.error("VLM OOM recovery applies to R1 and R2 only")
    run(args)
