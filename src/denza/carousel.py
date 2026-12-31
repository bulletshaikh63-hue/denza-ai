"""Approval-gated text carousel drafts from an injected content provider.

This module creates original, editable slide copy only. It does not fetch media,
copy reference scripts, render images, or publish to social platforms.
"""
from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any


class CarouselDraftError(ValueError):
    """Raised when carousel input or provider output is invalid."""


@dataclass(frozen=True)
class CarouselSlide:
    title: str
    body: str
    visual_hint: str = ""


@dataclass(frozen=True)
class CarouselDraft:
    topic: str
    slides: tuple[CarouselSlide, ...]
    status: str = "approval_required"
    generation_mode: str = "provider"


def _validated_text(value: Any, field: str, *, maximum: int) -> str:
    if not isinstance(value, str):
        raise CarouselDraftError(f"{field} must be text")
    normalized = value.strip()
    if not normalized or len(normalized) > maximum:
        raise CarouselDraftError(f"{field} must contain 1 to {maximum} characters")
    if any(ord(char) < 32 or ord(char) == 127 for char in normalized):
        raise CarouselDraftError(f"{field} contains unsupported control characters")
    return normalized


def create_carousel_draft(
    topic: str,
    *,
    generator: Callable[[str, int], Sequence[Mapping[str, Any]]],
    slide_count: int = 6,
) -> CarouselDraft:
    """Generate a validated carousel draft; publishing is intentionally out of scope.

    The provider receives only the topic and requested slide count. Its response
    must be a sequence of mappings with title/body and optional visual_hint text.
    """
    clean_topic = _validated_text(topic, "topic", maximum=500)
    if isinstance(slide_count, bool) or not isinstance(slide_count, int) or not 3 <= slide_count <= 10:
        raise CarouselDraftError("slide_count must be an integer from 3 to 10")
    if not callable(generator):
        raise CarouselDraftError("a configured content generator is required")

    try:
        generated = generator(clean_topic, slide_count)
    except Exception as exc:
        raise CarouselDraftError("carousel provider failed") from exc

    if isinstance(generated, (str, bytes, Mapping)) or not isinstance(generated, Sequence):
        raise CarouselDraftError("provider must return a sequence of slide objects")
    if len(generated) != slide_count:
        raise CarouselDraftError("provider returned an unexpected number of slides")

    slides: list[CarouselSlide] = []
    total_chars = 0
    for index, item in enumerate(generated, start=1):
        if not isinstance(item, Mapping):
            raise CarouselDraftError(f"slide {index} must be an object")
        title = _validated_text(item.get("title"), f"slide {index} title", maximum=80)
        body = _validated_text(item.get("body"), f"slide {index} body", maximum=400)
        visual_hint = item.get("visual_hint", "")
        if visual_hint != "":
            visual_hint = _validated_text(visual_hint, f"slide {index} visual_hint", maximum=200)
        total_chars += len(title) + len(body) + len(visual_hint)
        slides.append(CarouselSlide(title=title, body=body, visual_hint=visual_hint))

    if total_chars > 5000:
        raise CarouselDraftError("carousel copy exceeds the total text budget")
    if len({slide.title.casefold() for slide in slides}) != len(slides):
        raise CarouselDraftError("slide titles must be distinct")

    return CarouselDraft(topic=clean_topic, slides=tuple(slides))


def generate_carousel_draft(
    topic: str,
    *,
    slide_count: int = 6,
    language: str = "hinglish",
    analysis_brief: str = "",
    style_preset: str = "editorial",
    caption_style: str = "balanced",
    provider_call=None,
) -> tuple[CarouselDraft, str]:
    """Generate original slide copy with the configured Gemini/Groq JSON provider."""
    clean_topic = _validated_text(topic, "topic", maximum=500)
    if isinstance(slide_count, bool) or not isinstance(slide_count, int) or not 3 <= slide_count <= 10:
        raise CarouselDraftError("slide_count must be an integer from 3 to 10")
    if not isinstance(language, str) or language not in {"hinglish", "hindi", "english"}:
        raise CarouselDraftError("language must be hinglish, hindi, or english")
    if not isinstance(analysis_brief, str) or len(analysis_brief.strip()) > 1200:
        raise CarouselDraftError("analysis_brief must be text up to 1200 characters")
    if not isinstance(style_preset, str) or style_preset not in {"editorial", "bold", "minimal"}:
        raise CarouselDraftError("style_preset must be editorial, bold, or minimal")
    if not isinstance(caption_style, str) or caption_style not in {"balanced", "concise", "storytelling", "educational"}:
        raise CarouselDraftError("caption_style is unsupported")

    if provider_call is None:
        from .llm import complete_json
        provider_call = complete_json
    if not callable(provider_call):
        raise CarouselDraftError("a configured JSON provider is required")

    system = (
        "You write original, useful social-media carousel copy. Return JSON only with "
        "{\"slides\":[{\"title\":\"...\",\"body\":\"...\",\"visual_hint\":\"...\"}]}. "
        "Create exactly the requested number of slides. Write in the requested language. "
        "Use fresh wording; do not imitate a named creator or reproduce a reference script. "
        "Avoid unsupported statistics, medical/financial promises, guarantees and invented facts. "
        "Make every slide understandable on its own and keep the final slide a concise takeaway."
    )
    user = (
        f"Topic: {clean_topic}\nLanguage: {language}\nSlide count: {slide_count}\n"
        f"Analysis brief: {analysis_brief.strip() or 'Identify audience need, key takeaways and practical next step.'}\n"
        f"Style preset: {style_preset}\nCaption style: {caption_style}\n"
        "Return original, editable slide copy. Match the selected style and caption approach. "
        "Visual hints should describe simple original graphics, not copied artwork or external assets."
    )
    try:
        data, provider = provider_call(system, user, temperature=0.55, max_tokens=2200)
    except Exception as exc:
        raise CarouselDraftError("carousel content provider failed") from exc
    if not isinstance(data, Mapping) or not isinstance(data.get("slides"), Sequence):
        raise CarouselDraftError("no valid carousel response from configured providers")
    draft = create_carousel_draft(
        clean_topic,
        generator=lambda _topic, _count: data["slides"],
        slide_count=slide_count,
    )
    if not isinstance(provider, str) or provider not in {"gemini", "groq"}:
        raise CarouselDraftError("carousel provider identity could not be verified")
    return draft, provider
