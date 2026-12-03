"""Stage 18B-R2 — planner reliability controls (offline-testable; transport is injected).

Independently configurable knobs (see ``PlannerConfig``): reasoning parameter, output-token budget, parsing mode.
Named presets: P0 (historical Stage 17 behaviour, reproduced byte-for-byte), P1, P2.

Nothing here makes a network call by itself. ``run_planner`` takes a ``send`` callable returning the raw provider
JSON text (+ http status); the live pipeline supplies the real transport, tests supply synthetic responses.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from dataclasses import asdict, dataclass
from typing import Any, Callable, Mapping

PLANNER_SYSTEM_PROMPT = (
    "You decompose scientific questions into 1 to 3 concise search queries for retrieving "
    "relevant passages, tables, and figures from a technical paper corpus. "
    "Return ONLY a JSON array of 1 to 3 short query strings."
)
MAX_QUERIES = 3

# Fallback reasons (closed vocabulary)
FB_EMPTY = "empty_response"
FB_TRUNCATED = "truncated_finish_reason_length"
FB_NO_ARRAY = "no_json_array_found"
FB_INVALID_JSON = "invalid_json"
FB_SCHEMA_NOT_LIST = "schema_not_a_list"
FB_SCHEMA_ITEMS = "schema_non_string_items"
FB_EMPTY_LIST = "empty_query_list"
FB_PROVIDER_ERROR = "provider_error"
FB_NO_CHOICES = "no_choices_in_provider_response"


@dataclass(frozen=True)
class PlannerConfig:
    name: str
    reasoning_param: dict | None  # None => key OMITTED from the request (provider default applies)
    max_tokens: int
    coerce_nonstring_items: bool  # True only for P0 to reproduce the historical str(x) coercion
    description: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def config_sha256(self) -> str:
        return _sha(self.to_dict())

    def request_reasoning_field(self) -> str:
        return "omitted(provider_default)" if self.reasoning_param is None else json.dumps(self.reasoning_param, sort_keys=True)


PLANNER_PRESETS: dict[str, PlannerConfig] = {
    "P0": PlannerConfig("P0", None, 256, True, "Historical Stage 17 Gate 3 planner: reasoning omitted, 256 tokens"),
    "P1": PlannerConfig("P1", {"enabled": False}, 256, False, "Explicit reasoning disabled, 256 output tokens"),
    "P2": PlannerConfig("P2", {"enabled": False}, 512, False, "Explicit reasoning disabled, 512 output tokens"),
}


def resolve_planner_config(name: str = "P0", *, reasoning_enabled: bool | None | str = "preset",
                           max_tokens: int | None = None) -> PlannerConfig:
    """Resolve a preset and apply independent overrides (each knob is configurable on its own)."""
    if name not in PLANNER_PRESETS:
        raise ValueError(f"Unknown planner config {name!r}; expected one of {sorted(PLANNER_PRESETS)}")
    base = PLANNER_PRESETS[name]
    reasoning = base.reasoning_param
    if reasoning_enabled != "preset":
        reasoning = None if reasoning_enabled is None else {"enabled": bool(reasoning_enabled)}
    mt = base.max_tokens if max_tokens is None else int(max_tokens)
    if mt <= 0:
        raise ValueError("planner max_tokens must be positive")
    if reasoning == base.reasoning_param and mt == base.max_tokens:
        return base
    return PlannerConfig(f"{name}+override", reasoning, mt, base.coerce_nonstring_items, base.description + " (overridden)")


def build_planner_request(model_id: str, question: str, cfg: PlannerConfig) -> dict[str, Any]:
    body: dict[str, Any] = {
        "model": model_id,
        "temperature": 0.0,
        "max_tokens": cfg.max_tokens,
        "messages": [
            {"role": "system", "content": PLANNER_SYSTEM_PROMPT},
            {"role": "user", "content": question},
        ],
    }
    if cfg.reasoning_param is not None:
        body["reasoning"] = dict(cfg.reasoning_param)
    return body


def _sha(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()


def parse_planner_content(content: str, question: str, finish_reason: str | None, cfg: PlannerConfig) -> dict[str, Any]:
    """Classify one planner completion. Never raises. A single-query plan is valid.

    Returns planner_status, fallback_used, fallback_reason, schema_validation_status, queries, warnings.
    """
    warnings: list[str] = []
    text = content if isinstance(content, str) else ""
    stripped = text.strip()

    def fallback(reason: str, schema_status: str, *, json_valid: bool = False) -> dict[str, Any]:
        return {"planner_status": "fallback", "fallback_used": True, "fallback_reason": reason,
                "json_valid": json_valid, "schema_valid": False,
                "schema_validation_status": schema_status, "queries": [question], "warnings": warnings}

    if not stripped:
        return fallback(FB_TRUNCATED if finish_reason == "length" else FB_EMPTY, "not_attempted")
    start, end = stripped.find("["), stripped.rfind("]")
    if start == -1 or end <= start:
        return fallback(FB_TRUNCATED if finish_reason == "length" else FB_NO_ARRAY, "not_attempted")
    try:
        parsed = json.loads(stripped[start:end + 1])
    except json.JSONDecodeError:
        return fallback(FB_TRUNCATED if finish_reason == "length" else FB_INVALID_JSON, "invalid_json")
    if not isinstance(parsed, list):
        return fallback(FB_SCHEMA_NOT_LIST, "invalid_schema", json_valid=True)
    if not cfg.coerce_nonstring_items and any(not isinstance(x, str) for x in parsed):
        return fallback(FB_SCHEMA_ITEMS, "invalid_schema", json_valid=True)
    qs = [str(x).strip() for x in parsed if str(x).strip()]
    if not qs:
        return fallback(FB_EMPTY_LIST, "invalid_schema", json_valid=True)
    if len(qs) > MAX_QUERIES:
        warnings.append(f"extra_queries_dropped:{len(qs) - MAX_QUERIES}")
        qs = qs[:MAX_QUERIES]
    if finish_reason == "length":
        warnings.append("completion_budget_exhausted_but_array_complete")
    return {"planner_status": "success", "fallback_used": False, "fallback_reason": None,
            "json_valid": True, "schema_valid": True,
            "schema_validation_status": "valid", "queries": qs, "warnings": warnings}


def run_planner(*, qid: str, question: str, model_id: str, cfg: PlannerConfig,
                send: Callable[[dict[str, Any]], tuple[int | None, str]]) -> dict[str, Any]:
    """Build request -> ``send`` -> classify -> full telemetry receipt (never silently labels fallback as success).

    ``send(body)`` returns ``(http_status, raw_text)`` and may raise (recorded as provider_error).
    """
    body = build_planner_request(model_id, question, cfg)
    receipt: dict[str, Any] = {
        "schema": "wattbot-planner-receipt-v1", "question_id": qid,
        "planner_config": cfg.to_dict(), "planner_config_sha256": cfg.config_sha256(),
        "request": {"model": model_id, "max_tokens": cfg.max_tokens, "temperature": 0.0,
                    "reasoning_field": cfg.request_reasoning_field(), "request_sha256": _sha(body),
                    "system_prompt_sha256": hashlib.sha256(PLANNER_SYSTEM_PROMPT.encode()).hexdigest()},
        "finish_reason": None, "usage": None, "response_id": None, "latency_seconds": None,
        "raw_response_available": False, "raw_response": None,
    }
    t0 = time.perf_counter()
    try:
        http_status, raw_text = send(body)
    except Exception as exc:  # noqa: BLE001
        receipt["latency_seconds"] = round(time.perf_counter() - t0, 3)
        receipt.update(planner_status="fallback", fallback_used=True, fallback_reason=FB_PROVIDER_ERROR,
                       json_valid=False, schema_valid=False,
                       schema_validation_status="not_attempted", queries=[question], warnings=[],
                       provider_error=repr(exc)[:400])
        return receipt
    receipt["latency_seconds"] = round(time.perf_counter() - t0, 3)
    receipt["http_status"] = http_status
    receipt["raw_response"] = raw_text
    receipt["raw_response_available"] = bool(raw_text)
    try:
        data = json.loads(raw_text)
        if not isinstance(data, dict):
            raise ValueError("provider response is not an object")
    except (ValueError, TypeError):
        receipt.update(planner_status="fallback", fallback_used=True, fallback_reason=FB_INVALID_JSON,
                       json_valid=False, schema_valid=False,
                       schema_validation_status="not_attempted", queries=[question],
                       warnings=["provider_response_not_json"])
        return receipt
    receipt["response_id"] = data.get("id")
    usage = data.get("usage") or {}
    receipt["usage"] = {
        "prompt_tokens": usage.get("prompt_tokens"), "completion_tokens": usage.get("completion_tokens"),
        "reasoning_tokens": (usage.get("completion_tokens_details") or {}).get("reasoning_tokens"),
        "cost": usage.get("cost"),
    }
    choices = data.get("choices") or []
    if not choices:
        receipt.update(planner_status="fallback", fallback_used=True, fallback_reason=FB_NO_CHOICES,
                       json_valid=False, schema_valid=False,
                       schema_validation_status="not_attempted", queries=[question], warnings=[])
        return receipt
    ch = choices[0] or {}
    receipt["finish_reason"] = ch.get("finish_reason")
    content = (ch.get("message") or {}).get("content") or ""
    receipt.update(parse_planner_content(content, question, receipt["finish_reason"], cfg))
    return receipt


def legacy_stage17_queries(content: str, question: str) -> list[str]:
    """Verbatim copy of the Stage 17 parsing rule (used only to prove P0 equivalence in tests)."""
    try:
        start = content.find("[")
        end = content.rfind("]")
        parsed = json.loads(content[start: end + 1]) if start != -1 and end > start else []
        qs = [str(x).strip() for x in parsed if str(x).strip()][:3]
    except json.JSONDecodeError:
        qs = []
    return qs or [question]
