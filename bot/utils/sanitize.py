from __future__ import annotations

import re

HTML_RE = re.compile(r"<[^>]+>")


def sanitize_text(value: str | None, *, max_length: int) -> str:
    raw = value or ""
    clean = HTML_RE.sub("", raw)
    clean = clean.replace("\x00", "").strip()
    if len(clean) > max_length:
        clean = clean[:max_length].strip()
    return clean
