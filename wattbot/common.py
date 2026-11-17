"""Shared serialization, identifiers and dataset loading."""
from __future__ import annotations

import ast
import csv
import hashlib
import json
import re
from pathlib import Path, PureWindowsPath
from typing import Any, Iterable


def digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def file_hash(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for part in iter(lambda: f.read(1024 * 1024), b""):
            h.update(part)
    return h.hexdigest()


def workspace_path(root: Path, value: str | Path) -> Path:
    """Resolve preserved WattBot paths without rewriting authenticated metadata."""
    root = Path(root).resolve()
    windows = PureWindowsPath(str(value))
    if windows.drive and not Path(value).is_absolute():
        original = PureWindowsPath('E:/WattBot2026')
        prefix = windows.parts[:len(original.parts)]
        if tuple(part.casefold() for part in prefix) != tuple(part.casefold() for part in original.parts):
            raise ValueError('Windows artifact is outside the preserved WattBot workspace')
        relative = windows.parts[len(original.parts):]
        if '..' in relative:
            raise ValueError('Artifact path escapes the preserved WattBot workspace')
        path = root.joinpath(*relative).resolve()
        if not path.is_relative_to(root):
            raise ValueError('Artifact path resolves outside the migrated WattBot workspace')
        return path
    if '\\' in str(value) and not Path(value).is_absolute():
        if windows.root or '..' in windows.parts:
            raise ValueError('Relative Windows artifact escapes the preserved WattBot workspace')
        path = root.joinpath(*windows.parts).resolve()
        if not path.is_relative_to(root):
            raise ValueError('Artifact path resolves outside the migrated WattBot workspace')
        return path
    path = Path(value)
    return path if path.is_absolute() else root / path


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, rows: list[dict], fields: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields or list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def atomic_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    temp.replace(path)


def write_jsonl(path: Path, rows: Iterable[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    with temp.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")
    temp.replace(path)


def read_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def reference_ids(value: str | list[str] | None) -> list[str]:
    """Parse competition singleton/list citations; never evaluate executable text."""
    if value is None:
        return []
    if isinstance(value, str):
        value = value.strip()
        if value.lower() in {"", "is_blank", "nan", "none", "null", "[]"}:
            return []
        if value.startswith("["):
            try:
                value = ast.literal_eval(value)
            except (ValueError, SyntaxError) as exc:
                raise ValueError(f"Malformed citation list: {value!r}") from exc
            if not isinstance(value, list) or not all(isinstance(x, str) for x in value):
                raise ValueError("Citation list must contain strings")
        else:
            value = [value]
    return sorted({v.strip().lower() for v in value if v.strip().lower() not in {"", "is_blank"}})


def load_metadata(path: Path) -> list[dict[str, str]]:
    rows = read_csv(path)
    if not rows or not {"id", "title"} <= rows[0].keys():
        raise ValueError("Expected actual metadata columns id and title")
    ids = [r["id"] for r in rows]
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate metadata ids")
    if any(not re.fullmatch(r"[a-zA-Z0-9_-][a-zA-Z0-9_.-]*", v) for v in ids):
        raise ValueError("Unsafe document id")
    return sorted(rows, key=lambda r: r["id"])

