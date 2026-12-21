"""Section-preserving chunking with explicit lexical token accounting."""
from __future__ import annotations

import re
from typing import Any
from wattbot.common import digest

TOKEN = re.compile(r"\w+|[^\w\s]", re.UNICODE)


def token_count(text: str) -> int:
    return len(TOKEN.findall(text))


def split_text(text: str, size: int) -> list[str]:
    """Split at paragraph/sentence boundaries where possible; retain exact text."""
    matches = list(TOKEN.finditer(text))
    if not matches:
        return []
    result = []
    start = 0
    while start < len(matches):
        end = min(start + size, len(matches))
        if end < len(matches):
            for i in range(end - 1, start + size // 2, -1):
                gap = text[matches[i - 1].end():matches[i].start()]
                if "\n\n" in gap or matches[i - 1].group() in {".", "!", "?"}:
                    end = i
                    break
        a = 0 if start == 0 else matches[start].start()
        b = len(text) if end == len(matches) else matches[end].start()
        result.append(text[a:b].strip())
        start = end
    return result


def chunk_document(doc: dict[str, Any], size: int = 400) -> list[dict]:
    if size < 32:
        raise ValueError("chunk size must be at least 32 lexical tokens")
    chunks = []
    for section in doc["sections"]:
        groups: list[dict] = []
        for block in section["blocks"]:
            if not block["text"].strip():
                continue
            kind = block["content_type"]
            if (groups and kind == "text" and groups[-1]["content_type"] == "text"
                    and groups[-1]["page_number"] == block["page_number"]):
                groups[-1]["text"] += "\n\n" + block["text"]
                groups[-1]["source_bboxes"].append(block.get("bbox"))
            else:
                groups.append(dict(block) | {"source_bboxes": [block.get("bbox")]})
        ordinal = 0
        for group in groups:
            # Tables remain atomic (soft limit), preserving header/row relationships.
            # Captions are copied as context, and also retained as their own blocks.
            text = group["text"]
            caption = group.get("caption", "")
            if caption and caption not in text:
                text = caption + "\n\n" + text
            pieces = [text] if group["content_type"] == "table" else split_text(text, size)
            for piece in pieces:
                # Include all indexed context so future embedding caches cannot reuse
                # an ID after a title/heading change alters the retrieval input.
                identity = [doc["doc_id"], doc["title"], section["path"], section["section_id"],
                            group["page_number"], group["content_type"], ordinal, size, piece]
                chunks.append({"chunk_id": f'{doc["doc_id"]}:c:{digest(identity)[:20]}',
                               "doc_id": doc["doc_id"], "ref_id": doc["doc_id"],
                               "title": doc["title"], "section_id": section["section_id"],
                               "section": section["heading"], "section_path": section["path"],
                               "page_number": group["page_number"], "content_type": group["content_type"],
                               "source_bboxes": group["source_bboxes"], "caption": caption,
                               "token_count": token_count(piece), "oversized": token_count(piece) > size,
                               "text": piece})
                ordinal += 1
    return chunks

