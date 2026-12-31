"""Persistent, validated style profiles for individual publishing pages.

Profiles live under data/pages/<page_id>/style.json. The legacy root brain.json
remains the fallback and is never rewritten by profile operations.
"""
from __future__ import annotations

import math
import re
from datetime import datetime, timezone
from pathlib import Path

from .util import load_json, save_json

DEFAULT_PROFILE = {
    "brand_name": "",
    "brand_voice": "",
    "language": "",
    "niche": "",
    "audience": "",
    "content_pillars": [],
    "preferred_hooks": [],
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
    for key in ("content_pillars", "preferred_hooks", "banned_words"):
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


def approve_feedback_suggestion(root: str | Path, page_id: str, suggestion: dict,
                                *, human_approved: bool) -> dict:
    """Apply one evidence-backed analytics suggestion only after explicit page-owner approval."""
    page = _page_key(page_id)
    if human_approved is not True:
        raise ValueError("Human approval is required before learning a page preference")
    if not isinstance(suggestion, dict) or suggestion.get("account_id") != page:
        raise ValueError("Feedback suggestion must belong to the selected page")
    evidence = suggestion.get("evidence_provenance")
    if suggestion.get("eligible_for_approval") is not True or not isinstance(evidence, dict):
        raise ValueError("Fresh, validated analytics provenance is required before feedback approval")
    if evidence.get("source") != "user_imported_platform_insights_csv" or evidence.get("freshness_status") != "fresh":
        raise ValueError("Feedback evidence must come from a fresh platform-insights import")
    if evidence.get("invalid_or_future_date_count") != 0:
        raise ValueError("Feedback evidence contains invalid or future post dates")
    imported_at = evidence.get("imported_at")
    try:
        parsed_import = datetime.fromisoformat(imported_at.replace("Z", "+00:00")) if isinstance(imported_at, str) else None
    except ValueError:
        parsed_import = None
    if parsed_import is None or parsed_import.tzinfo is None:
        raise ValueError("Feedback evidence requires a timezone-aware import timestamp")
    import_date = parsed_import.astimezone(timezone.utc).date()
    age_days = (datetime.now(timezone.utc).date() - import_date).days
    if age_days < 0 or age_days > 30:
        raise ValueError("Feedback evidence import timestamp must be current and no more than 30 days old")
    if suggestion.get("approval_block_reason") is not None:
        raise ValueError("Feedback evidence is marked as blocked")
    if suggestion.get("platform") not in {"instagram", "youtube"}:
        raise ValueError("Feedback suggestion must identify a supported platform")
    if suggestion.get("dimension") not in {"content_pillar", "hook_type"}:
        raise ValueError("Unsupported feedback dimension")
    value = suggestion.get("value")
    if not isinstance(value, str) or not value.strip() or len(value) > 120:
        raise ValueError("Feedback value must be short text")
    sample_count = suggestion.get("sample_count")
    uplift_value = suggestion.get("uplift_ratio")
    if isinstance(sample_count, bool) or not isinstance(sample_count, int):
        raise ValueError("Feedback sample_count must be an integer")
    if isinstance(uplift_value, bool) or not isinstance(uplift_value, (int, float)):
        raise ValueError("Feedback uplift_ratio must be numeric")
    uplift = float(uplift_value)
    if not math.isfinite(uplift) or sample_count < 3 or uplift <= 1:
        raise ValueError("At least three samples and a finite above-baseline signal are required")
    profile = load_page_profile(root, page)
    field = "content_pillars" if suggestion["dimension"] == "content_pillar" else "preferred_hooks"
    values = profile[field]
    if value.strip() not in values:
        if len(values) >= 50:
            raise ValueError("Page preference list is full")
        values.append(value.strip())
    save_page_profile(root, page, profile)
    return profile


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
    if profile.get("preferred_hooks"):
        instruction_lines.append("Preferred hooks supported by approved page analytics: " + ", ".join(profile["preferred_hooks"]))
    effective["custom_instructions"] = "\n".join(line for line in instruction_lines if line)
    if profile.get("banned_words"):
        existing = list(effective.get("banned_words", []))
        effective["banned_words"] = list(dict.fromkeys(existing + profile["banned_words"]))
    # Render options are passed to the existing renderer as brain settings.
    for key in ("framing", "cut_style", "caption_font", "caption_color",
                "caption_size", "caption_position"):
        effective["page_" + key] = profile[key]
    return effective
