"""Analyze user-supplied reference-reel notes into an original editing brief.

No URL fetching, private-feed access, media downloading, script copying, or
publishing occurs in this module.
"""
from __future__ import annotations

import math
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any


class ReferenceAnalysisError(ValueError):
    """Raised when reference input or analysis-provider output is invalid."""


@dataclass(frozen=True)
class ReferenceReelAnalysis:
    topic: str
    hook_type: str
    pacing_notes: str
    structure: tuple[str, ...]
    format: str
    original_brief: str
    status: str = "approval_required"


def _text(value: Any, field: str, *, maximum: int, minimum: int = 1) -> str:
    if not isinstance(value, str):
        raise ReferenceAnalysisError(f"{field} must be text")
    clean = value.strip()
    if not minimum <= len(clean) <= maximum:
        raise ReferenceAnalysisError(f"{field} must contain {minimum} to {maximum} characters")
    if any((ord(char) < 32 and char not in "\n\t") or ord(char) == 127 for char in clean):
        raise ReferenceAnalysisError(f"{field} contains unsupported control characters")
    return clean


def _normalized(value: str) -> str:
    return re.sub(r"\s+", " ", value.casefold()).strip()


def analyze_reference_reel(
    reference: Mapping[str, Any],
    *,
    authorized: bool,
    analyzer: Callable[[Mapping[str, Any]], Mapping[str, Any]],
) -> ReferenceReelAnalysis:
    """Analyze supplied notes only and return an original, approval-required brief."""
    if authorized is not True:
        raise PermissionError("Explicit authorization to analyze this reference is required")
    if not isinstance(reference, Mapping):
        raise ReferenceAnalysisError("reference metadata must be an object")

    title = _text(reference.get("title"), "reference title", maximum=160)
    description_raw = reference.get("description", "")
    description = "" if description_raw == "" else _text(
        description_raw, "reference description", maximum=1000
    )
    duration = reference.get("duration_seconds")
    if (isinstance(duration, bool) or not isinstance(duration, (int, float))
            or not math.isfinite(duration) or not 1 <= duration <= 1800):
        raise ReferenceAnalysisError("duration_seconds must be finite and between 1 and 1800")
    media_format = reference.get("format", "unknown")
    if not isinstance(media_format, str) or media_format not in {"vertical", "square", "horizontal", "unknown"}:
        raise ReferenceAnalysisError("format must be vertical, square, horizontal, or unknown")
    transcript = reference.get("transcript_excerpt", "")
    if transcript != "":
        transcript = _text(transcript, "transcript excerpt", maximum=5000)

    clean_reference = {
        "title": title,
        "description": description,
        "duration_seconds": float(duration),
        "format": media_format,
        "transcript_excerpt": transcript,
    }
    if not callable(analyzer):
        raise ReferenceAnalysisError("a configured analysis provider is required")
    try:
        result = analyzer(clean_reference)
    except Exception as exc:
        raise ReferenceAnalysisError("reference analysis provider failed") from exc
    if not isinstance(result, Mapping):
        raise ReferenceAnalysisError("analysis provider must return an object")

    topic = _text(result.get("topic"), "analysis topic", maximum=160)
    hook_type = _text(result.get("hook_type"), "hook type", maximum=80)
    pacing = _text(result.get("pacing_notes"), "pacing notes", maximum=400)
    output_format = _text(result.get("format"), "format analysis", maximum=80)
    brief = _text(result.get("original_brief"), "original brief", maximum=800, minimum=40)
    raw_structure = result.get("structure")
    if (isinstance(raw_structure, (str, bytes, Mapping))
            or not isinstance(raw_structure, Sequence) or not 2 <= len(raw_structure) <= 8):
        raise ReferenceAnalysisError("structure must contain 2 to 8 steps")
    structure = tuple(
        _text(step, f"structure step {index}", maximum=160)
        for index, step in enumerate(raw_structure, start=1)
    )

    source_text = "\n".join((title, description, transcript))
    source_sentences = [
        _normalized(part) for part in re.split(r"[.!?\n]+", source_text)
        if len(_normalized(part)) >= 24
    ]
    generated_text = "\n".join((topic, hook_type, pacing, output_format, brief, *structure))
    normalized_generated = _normalized(generated_text)
    if any(sentence in normalized_generated for sentence in source_sentences):
        raise ReferenceAnalysisError("analysis must not reproduce source wording verbatim")

    return ReferenceReelAnalysis(
        topic=topic,
        hook_type=hook_type,
        pacing_notes=pacing,
        structure=structure,
        format=output_format,
        original_brief=brief,
    )
