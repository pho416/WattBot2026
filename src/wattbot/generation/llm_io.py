"""Shared, single-attempt HTTP and strict JSON boundaries for model execution."""
from __future__ import annotations

import json

import re
import urllib.error
import urllib.parse
import urllib.request

MAX_RESPONSE_BYTES = 8 * 1024 * 1024


class ModelResponseError(ValueError):
    """Operational model/schema failure; never a scientific refusal."""


class TransportError(RuntimeError):
    def __init__(self, message, *, raw_response="", http_status=None):
        super().__init__(message)
        self.raw_response = raw_response
        self.http_status = http_status


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None  # One reserved attempt must never follow another request.


def validate_endpoint(endpoint):
    parsed = urllib.parse.urlsplit(endpoint)
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username or
            parsed.password or parsed.query or parsed.fragment):
        raise ValueError("Model endpoint must be HTTPS without credentials/query/fragment")
    return endpoint.rstrip("/")


def redact(text, key):
    return str(text).replace(key, "[REDACTED_API_KEY]") if key else str(text)


def json_object(text, *, allow_fence=False):
    if not isinstance(text, str):
        raise ModelResponseError("Model content must be text")
    text = text.strip()
    if allow_fence:
        fenced = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", text, re.S)
        if fenced:
            text = fenced[1]
    try:
        def nonfinite(value):
            raise ValueError(f'Nonfinite JSON constant: {value}')
        data = json.loads(text, parse_constant=nonfinite)
    except (ValueError, TypeError) as error:
        raise ModelResponseError("Invalid model JSON; raw response must be retained") from error
    if not isinstance(data, dict):
        raise ModelResponseError("Model JSON must be an object")
    return data


def request_json(endpoint, body, key, timeout, *, headers=None, opener=None):
    """Bounded response, no redirects/retries, sanitized body on every failure."""
    validate_endpoint(endpoint)
    request = urllib.request.Request(endpoint, data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key,
                 **(headers or {})}, method="POST")
    open_request = opener or urllib.request.build_opener(NoRedirect()).open
    try:
        with open_request(request, timeout=timeout) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
        text = redact(raw.decode("utf-8", errors="replace"), key)
        if len(raw) > MAX_RESPONSE_BYTES:
            raise TransportError("Response exceeds 8 MiB", raw_response=text[:MAX_RESPONSE_BYTES])
        try:
            return json_object(text)
        except ModelResponseError as error:
            raise TransportError(str(error), raw_response=text) from None
    except urllib.error.HTTPError as error:
        text = redact(error.read(MAX_RESPONSE_BYTES).decode("utf-8", errors="replace"), key)
        raise TransportError(f"HTTP {error.code}: {text}", raw_response=text, http_status=error.code) from None
    except TransportError:
        raise
    except Exception as error:
        raise TransportError(redact(str(error), key)) from None


def openrouter_headers(referer="https://github.com/pho416/WattBot2026", title="WattBot2026"):
    if any("\n" in x or "\r" in x for x in (referer, title)):
        raise ValueError("Invalid attribution headers")
    return {"HTTP-Referer": referer, "X-Title": title}



