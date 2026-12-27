"""Validated per-page brand/niche configuration stored separately by page ID."""
from __future__ import annotations

import math
import re
from pathlib import Path
from .util import load_json, save_json

DEFAULTS = {
    "language": "hinglish", "niche": "", "audience": "", "brand_voice": "",
    "content_pillars": [], "banned_words": [], "target_duration_sec": 35,
    "cut_style": "balanced", "caption_font": "sans",
    "caption_color": "#FFFFFF", "caption_size": "medium",
    "caption_position": "lower_third", "aspect_ratio": "9:16",
    "music_volume_percent": 18,
}


def _page_key(page_id: str) -> str:
    if not isinstance(page_id, str):
        raise ValueError("page_id must be text")
    value = page_id.strip()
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

    enum_values = {
        "cut_style": {"tight", "balanced", "relaxed"},
        "caption_font": {"sans", "serif", "mono"},
        "caption_size": {"small", "medium", "large"},
        "caption_position": {"top", "middle", "lower_third"},
        "aspect_ratio": {"9:16", "1:1", "16:9"},
    }
    for key, allowed in enum_values.items():
        if not isinstance(result[key], str) or result[key] not in allowed:
            raise ValueError(f"{key} must be one of: {', '.join(sorted(allowed))}")

    color = result["caption_color"]
    if not isinstance(color, str) or re.fullmatch(r"#[0-9A-Fa-f]{6}", color) is None:
        raise ValueError("caption_color must be a six-digit hex color")
    result["caption_color"] = color.upper()

    volume = result["music_volume_percent"]
    if isinstance(volume, bool) or not isinstance(volume, int) or not 0 <= volume <= 100:
        raise ValueError("music_volume_percent must be an integer from 0 to 100")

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
