"""Create an original creative brief from user-supplied reference-Reel observations.

This module deliberately does not fetch, download, transcribe, or reproduce a
reference video. Callers must supply public/authorized observations or metadata.
The output describes high-level structure, never copies the source script.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class ReferenceObservation:
    source_label: str
    topic: str
    opening_pattern: str
    story_beats: tuple[str, ...]
    visual_style: str = ""
    pacing: str = ""
    call_to_action_type: str = ""


@dataclass(frozen=True)
class OriginalBrief:
    working_title: str
    hook_direction: str
    beat_outline: tuple[str, ...]
    visual_direction: str
    pacing_direction: str
    call_to_action: str
    originality_note: str


def build_original_brief(
    observation: ReferenceObservation,
    *,
    own_topic: str,
    audience: str,
    brand_voice: str = "clear, useful and conversational",
) -> OriginalBrief:
    """Translate high-level observations into a distinct brief for a new topic."""
    topic = own_topic.strip()
    audience = audience.strip()
    if not topic:
        raise ValueError("own_topic is required")
    if not audience:
        raise ValueError("audience is required")

    beats = [str(x).strip() for x in observation.story_beats if str(x).strip()]
    outline = (
        f"Open with an original question or surprising context about {topic}.",
        f"Explain the key idea in plain language for {audience}.",
        "Add one independently verified example, demonstration or useful takeaway.",
        "Close with a concise summary and a relevant next step.",
    )
    opening = observation.opening_pattern.strip().lower() or "direct explanatory opening"
    return OriginalBrief(
        working_title=f"{topic}: a practical breakdown",
        hook_direction=(
            f"Use a {opening} structure as an abstract pacing reference, "
            f"but write a new hook in the voice: {brand_voice}."
        ),
        beat_outline=outline,
        visual_direction=(
            f"Use original visuals suited to {topic}; broad reference mood: "
            f"{observation.visual_style.strip() or 'clean, legible short-form visuals'}."
        ),
        pacing_direction=(
            f"Keep transitions purposeful and accessible; pacing reference: "
            f"{observation.pacing.strip() or 'tight, steady progression'}."
        ),
        call_to_action=(
            f"Invite {audience} to try, discuss or save the useful takeaway; "
            "do not reuse the reference creator's wording."
        ),
        originality_note=(
            "Only high-level format observations were used. Do not copy the source "
            "script, exact hook, sequence wording, distinctive graphics, or audio."
        ),
    )
