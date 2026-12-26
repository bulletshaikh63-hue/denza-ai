"""Create an original creative brief from user-supplied reference-Reel observations.

No source video is fetched or copied; only high-level observations supplied by
the user are accepted.
"""
from __future__ import annotations

from dataclasses import dataclass

from denza.reference_url import validate_reference_video_url


@dataclass(frozen=True)
class ReferenceObservation:
    source_label: str
    topic: str
    opening_pattern: str
    story_beats: tuple[str, ...]
    visual_style: str = ""
    pacing: str = ""
    call_to_action_type: str = ""
    source_url: str = ""


@dataclass(frozen=True)
class OriginalBrief:
    working_title: str
    hook_direction: str
    beat_outline: tuple[str, ...]
    visual_direction: str
    pacing_direction: str
    call_to_action: str
    originality_note: str
    source_url: str = ""


_CTA_DIRECTIONS = {
    "comment": "Ask the audience to share an original question or experience in the comments.",
    "save": "Suggest saving the practical takeaway for later reference.",
    "try": "Invite the audience to try the safe, practical next step in their own context.",
    "follow": "Invite the audience to follow for more original lessons on this topic.",
    "visit": "Direct the audience to the creator's own relevant resource for further detail.",
}


def _bounded_text(value: object, field: str, limit: int = 500) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{field} must be text")
    value = value.strip()
    if len(value) > limit:
        raise ValueError(f"{field} exceeds {limit} characters")
    if any(ord(char) < 32 and char not in "\\t\\n\\r" for char in value):
        raise ValueError(f"{field} contains unsupported control characters")
    return value


def build_original_brief(
    observation: ReferenceObservation,
    *,
    own_topic: str,
    audience: str,
    brand_voice: str = "clear, useful and conversational",
) -> OriginalBrief:
    """Translate safe, high-level observations into a distinct creative brief."""
    if not isinstance(observation, ReferenceObservation):
        raise ValueError("A ReferenceObservation is required")

    _bounded_text(observation.source_label, "source_label", 160)
    _bounded_text(observation.topic, "observation.topic", 300)
    topic = _bounded_text(own_topic, "own_topic")
    audience = _bounded_text(audience, "audience")
    voice = _bounded_text(brand_voice, "brand_voice")
    if not topic:
        raise ValueError("own_topic is required")
    if not audience:
        raise ValueError("audience is required")

    source_url = _bounded_text(observation.source_url, "source_url", 2048)
    if source_url:
        source_url = validate_reference_video_url(source_url)
    opening = _bounded_text(observation.opening_pattern, "opening_pattern") or "direct explanatory opening"
    visual = _bounded_text(observation.visual_style, "visual_style") or "clean, legible short-form visuals"
    pacing = _bounded_text(observation.pacing, "pacing") or "tight, steady progression"
    cta_type = _bounded_text(observation.call_to_action_type, "call_to_action_type", 120).casefold()
    if cta_type and cta_type not in _CTA_DIRECTIONS:
        raise ValueError("call_to_action_type must be one of: comment, save, try, follow, visit")

    if not isinstance(observation.story_beats, (tuple, list)) or len(observation.story_beats) > 12:
        raise ValueError("story_beats must be a list of up to 12 short text items")
    for beat in observation.story_beats:
        _bounded_text(beat, "story beat", 240)

    outline = (
        f"Open with an original question or surprising context about {topic}.",
        f"Explain the key idea in plain language for {audience}.",
        "Add one independently verified example, demonstration or useful takeaway.",
        "Close with a concise summary and a relevant next step.",
    )
    cta = _CTA_DIRECTIONS.get(
        cta_type,
        "Invite the audience to try, discuss or save the useful takeaway.",
    )
    return OriginalBrief(
        working_title=f"{topic}: a practical breakdown",
        hook_direction=f"Use a {opening.lower()} structure as an abstract pacing reference, but write a new hook in the voice: {voice}.",
        beat_outline=outline,
        visual_direction=f"Use original visuals suited to {topic}; broad reference mood: {visual}.",
        pacing_direction=f"Keep transitions purposeful and accessible; pacing reference: {pacing}.",
        call_to_action=f"{cta} Keep the wording original for {audience}; do not reuse the reference creator's phrasing.",
        originality_note="Only high-level format observations were used. Do not copy the source script, exact hook, sequence wording, distinctive graphics, or audio.",
        source_url=source_url,
    )
