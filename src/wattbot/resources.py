"""Local process/hardware measurements without requiring accelerator libraries."""
from __future__ import annotations

import os
import platform
import threading
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
import psutil


class MemoryMonitor:
    def __init__(self) -> None:
        self.process = psutil.Process()
        self.peak_rss = self.process.memory_info().rss
        self.stop_event = threading.Event()
        self.thread = threading.Thread(target=self._sample, daemon=True)
        self.thread.start()

    def _sample(self) -> None:
        while not self.stop_event.wait(0.05):
            self.peak_rss = max(self.peak_rss, self.process.memory_info().rss)

    def finish(self) -> dict:
        self.stop_event.set()
        self.thread.join()
        memory = self.process.memory_info()
        return {"peak_rss_bytes_sampled": max(self.peak_rss, memory.rss),
                "os_process_peak_working_set_bytes": getattr(memory, "peak_wset", None),
                "final_rss_bytes": memory.rss, "sampling_interval_ms": 50}


def hardware() -> dict:
    packages = {}
    for name in ["torch", "sentence-transformers", "transformers", "tokenizers", "huggingface-hub", "faiss-cpu", "bm25s", "numpy", "psutil"]:
        try:
            packages[name] = version(name)
        except PackageNotFoundError:
            packages[name] = None
    return {"platform": platform.platform(), "processor": platform.processor(),
            "python": platform.python_version(), "logical_cpus": os.cpu_count(),
            "physical_cpus": psutil.cpu_count(logical=False),
            "ram_total_bytes": psutil.virtual_memory().total,
            "ram_available_bytes_at_start": psutil.virtual_memory().available,
            "packages": packages}


def directory_bytes(path: Path) -> int:
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file()) if path.exists() else 0

