"""Persistent, validated style profiles for individual publishing pages.

Profiles live under data/pages/<page_id>/style.json. The legacy root brain.json
remains the fallback and is never rewritten by profile operations.
"""
from __future__ import annotations

import re
from pathlib import Path

from .util import load_json, save_json

DEFAULT_PROFILE = {
    "brand_name": "",
    "brand_voice": "",
    "language": "",
    "niche": "",
    "audience": "",
    "content_pillars": [],
    "banned_words": [],
    "caption_style": "",
    "caption_footer": "",
    "framing": "9:16",
    "cut_style": "balanced",
    "caption_font": "sans",
    "caption_color": "#FFFFFF",
    "caption_size": "medium",
    "caption_position": "lower_third",
    "target_duration_sec": 38,
}

def _page_key(page_id: str) -> str:
    if not isinstance(page_id, str):
        raise ValueError("page_id must be text")
    key = page_id.strip()
    if not key or len(key) > 80 or not re.fullmatch(r"[A-Za-z0-9_-]+", key):
        raise ValueError("page_id must contain only letters, numbers, '_' or '-'")
    return key

def validate_profile(data: dict) -> dict:
    if not isinstance(data, dict):
        raise ValueError("Style profile must be an object")
    result = {**DEFAULT_PROFILE, **data}
    for key in ("brand_name", "brand_voice", "language", "niche", "audience",
                "caption_style", "caption_footer"):
        if not isinstance(result[key], str) or len(result[key]) > 500:
            raise ValueError(f"{key} must be text up to 500 characters")
    for key in ("content_pillars", "banned_words"):
        value = result[key]
        if not isinstance(value, list) or len(value) > 50 or not all(
            isinstance(item, str) and len(item) <= 120 for item in value
        ):
            raise ValueError(f"{key} must be a list of up to 50 short strings")
        result[key] = list(value)
    duration = result["target_duration_sec"]
    if isinstance(duration, bool) or not isinstance(duration, int) or not 10 <= duration <= 180:
        raise ValueError("target_duration_sec must be an integer between 10 and 180")
    enums = {
        "framing": {"9:16", "1:1", "16:9"},
        "cut_style": {"tight", "balanced", "relaxed"},
        "caption_font": {"sans", "serif", "mono"},
        "caption_size": {"small", "medium", "large"},
        "caption_position": {"top", "middle", "lower_third"},
    }
    for key, allowed in enums.items():
        if not isinstance(result[key], str) or result[key] not in allowed:
            raise ValueError(f"{key} must be one of: {', '.join(sorted(allowed))}")
    color = result["caption_color"]
    if not isinstance(color, str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}", color):
        raise ValueError("caption_color must be a six-digit hex color")
    result["caption_color"] = color.upper()
    return result

def profile_path(root: str | Path, page_id: str) -> Path:
    return Path(root) / "data" / "pages" / _page_key(page_id) / "style.json"

def load_page_profile(root: str | Path, page_id: str) -> dict:
    return validate_profile(load_json(profile_path(root, page_id), {}))

def save_page_profile(root: str | Path, page_id: str, data: dict) -> dict:
    profile = validate_profile(data)
    save_json(profile_path(root, page_id), profile)
    return profile

def list_page_profiles(root: str | Path) -> list[str]:
    pages = Path(root) / "data" / "pages"
    if not pages.is_dir():
        return []
    return sorted(path.name for path in pages.iterdir()
                  if path.is_dir() and re.fullmatch(r"[A-Za-z0-9_-]{1,80}", path.name)
                  and (path / "style.json").is_file())

def apply_page_profile(brain: dict, profile: dict) -> dict:
    """Return an effective brain without mutating the shared legacy brain."""
    effective = dict(brain)
    mapping = {
        "brand_name": "brand_name",
        "language": "language",
        "niche": "niche",
        "target_duration_sec": "target_duration_sec",
        "caption_footer": "caption_footer",
    }
    for source, target in mapping.items():
        if profile.get(source):
            effective[target] = profile[source]
    instruction_lines = [str(effective.get("custom_instructions", "")).strip()]
    if profile.get("brand_voice"):
        instruction_lines.append("Page brand voice: " + profile["brand_voice"])
    if profile.get("audience"):
        instruction_lines.append("Target audience: " + profile["audience"])
    if profile.get("caption_style"):
        instruction_lines.append("Caption style: " + profile["caption_style"])
    if profile.get("content_pillars"):
        instruction_lines.append("Content pillars: " + ", ".join(profile["content_pillars"]))
    effective["custom_instructions"] = "\n".join(line for line in instruction_lines if line)
    if profile.get("banned_words"):
        existing = list(effective.get("banned_words", []))
        effective["banned_words"] = list(dict.fromkeys(existing + profile["banned_words"]))
    # Render options are passed to the existing renderer as brain settings.
    for key in ("framing", "cut_style", "caption_font", "caption_color",
                "caption_size", "caption_position"):
        effective["page_" + key] = profile[key]
    return effective
