"""Model-token-aware passage windows; original chunks and citation IDs stay intact."""
from __future__ import annotations

from wattbot.common import digest

WINDOW_SCHEMA = 1


def contextual_prefix(chunk: dict, tokenizer) -> str:
    def bounded(text: str, count: int) -> str:
        ids = tokenizer.encode(text, add_special_tokens=False, truncation=False, verbose=False)
        return tokenizer.decode(ids[:count], skip_special_tokens=True) if len(ids) > count else text
    path = [s for s in chunk["section_path"] if s.strip().lower() != chunk["title"].strip().lower()]
    return f"Title: {bounded(chunk['title'], 40)}\nSection: {bounded(' > '.join(path), 24)}\n"


def passage_windows(chunk: dict, tokenizer, body_tokens: int = 320, overlap: int = 32) -> list[dict]:
    if body_tokens < 32 or not 0 <= overlap < body_tokens:
        raise ValueError("Invalid window token budget/overlap")
    prefix = contextual_prefix(chunk, tokenizer)
    text = chunk["text"]
    result = []

    def append(body: str, start: int, end: int, row_range: list[int] | None = None) -> None:
        if not body.strip():
            return
        wid = f"{chunk['chunk_id']}:w:{digest([WINDOW_SCHEMA, prefix, body_tokens, overlap, start, end, body])[:16]}"
        result.append({"window_id": wid, "chunk_id": chunk["chunk_id"], "doc_id": chunk["doc_id"],
                       "char_start": start, "char_end": end, "row_range": row_range,
                       "text": prefix + body, "body": body,
                       "token_count": len(tokenizer.encode(prefix + body, add_special_tokens=False, truncation=False, verbose=False))})

    # Keep table rows together and repeat their header/caption. A single overlong row
    # falls back to token windows and is explicitly marked, rather than silently cut.
    lines = text.splitlines(keepends=True)
    table_start = next((i for i, line in enumerate(lines) if line.lstrip().startswith("|")), None)
    if chunk.get("content_type") == "table" and table_start is not None and table_start + 1 < len(lines):
        header = "".join(lines[:table_start + 2])
        data = lines[table_start + 2:]
        if data and len(tokenizer.encode(header, add_special_tokens=False, truncation=False, verbose=False)) < body_tokens // 2:
            group, first = [], 0
            offsets = [0]
            for line in lines:
                offsets.append(offsets[-1] + len(line))
            for i, row in enumerate(data):
                body = header + "".join(group) + row
                if len(tokenizer.encode(body, add_special_tokens=False, truncation=False, verbose=False)) > body_tokens:
                    if group:
                        append(header + "".join(group), offsets[table_start + 2 + first],
                               offsets[table_start + 2 + i], [first, i])
                    group, first = [], i
                    if len(tokenizer.encode(header + row, add_special_tokens=False, truncation=False, verbose=False)) > body_tokens:
                        break
                group.append(row)
            else:
                if group:
                    append(header + "".join(group), offsets[table_start + 2 + first], len(text), [first, len(data)])
                return result
            result.clear()

    # Full offsets are required before windowing. This text is not model input;
    # each returned passage is length checked separately before inference.
    tokens = tokenizer(text, add_special_tokens=False, return_offsets_mapping=True,
                       truncation=False, verbose=False)
    offsets = tokens["offset_mapping"]
    if not offsets:
        return []
    for start in range(0, len(offsets), body_tokens - overlap):
        stop = min(start + body_tokens, len(offsets))
        a, b = offsets[start][0], offsets[stop - 1][1]
        append(text[a:b], a, b)
        if stop == len(offsets):
            break
    return result


def expand_same_section(chunk: dict, ordered_chunks: list[dict], neighbors: int = 1) -> dict:
    """Optional bounded context expansion, preserving seed and added chunk provenance."""
    candidates = [c for c in ordered_chunks if c["section_id"] == chunk["section_id"] and c["doc_id"] == chunk["doc_id"]]
    pos = next(i for i, c in enumerate(candidates) if c["chunk_id"] == chunk["chunk_id"])
    chosen = candidates[max(0, pos - neighbors):pos + neighbors + 1]
    return {"seed_chunk_id": chunk["chunk_id"], "context_chunk_ids": [c["chunk_id"] for c in chosen],
            "text": "\n\n".join(c["text"] for c in chosen)}

