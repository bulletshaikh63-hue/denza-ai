"""Validated per-page brand/niche configuration stored separately by page ID."""
from __future__ import annotations

import math
import re
from pathlib import Path
from .util import load_json, save_json

DEFAULTS = {
    "language": "hinglish", "niche": "", "audience": "", "brand_voice": "",
    "content_pillars": [], "banned_words": [], "target_duration_sec": 35,
}


def _page_key(page_id: str) -> str:
    value = str(page_id).strip()
    if not value or len(value) > 100 or not re.fullmatch(r"[A-Za-z0-9_-]+", value):
        raise ValueError("page_id must contain only letters, numbers, '_' or '-'")
    return value


def validate_brain(data: dict) -> dict:
    if not isinstance(data, dict):
        raise ValueError("Page brain must be an object")
    # Copy mutable defaults so one caller cannot mutate another page's defaults.
    result = {**DEFAULTS, **data}
    for key in ("content_pillars", "banned_words"):
        result[key] = list(result[key]) if isinstance(result[key], list) else result[key]
    for key in ("language", "niche", "audience", "brand_voice"):
        if not isinstance(result[key], str) or len(result[key]) > 500:
            raise ValueError(f"{key} must be a string up to 500 characters")
    for key in ("content_pillars", "banned_words"):
        if not isinstance(result[key], list) or len(result[key]) > 50 or not all(isinstance(x, str) and len(x) <= 120 for x in result[key]):
            raise ValueError(f"{key} must be a list of up to 50 short strings")
    duration = result["target_duration_sec"]
    if isinstance(duration, bool) or not isinstance(duration, int) or not 10 <= duration <= 180:
        raise ValueError("target_duration_sec must be an integer between 10 and 180")
    return result


def load_page_brain(root: str | Path, page_id: str) -> dict:
    key = _page_key(page_id)
    path = Path(root) / "pages" / key / "brain.json"
    return validate_brain(load_json(path, {}))


def save_page_brain(root: str | Path, page_id: str, data: dict) -> dict:
    key = _page_key(page_id)
    result = validate_brain(data)
    path = Path(root) / "pages" / key / "brain.json"
    save_json(path, result)
    return result
