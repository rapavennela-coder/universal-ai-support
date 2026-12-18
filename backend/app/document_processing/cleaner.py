"""Document cleaning: normalise whitespace and strip obvious noise before
chunking. Content is untrusted: nothing here executes it."""
from __future__ import annotations

import re


def clean_text(text: str) -> str:
    if not text:
        return ""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    # de-hyphenate words broken across lines
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)
    return text.strip()


def clean_pages(pages: list[dict]) -> list[dict]:
    out = []
    for page in pages:
        cleaned = clean_text(page.get("text", ""))
        if cleaned:
            out.append({"page": page.get("page", 1), "text": cleaned})
    return out
