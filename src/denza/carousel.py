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
    if any(ord(char) < 32 and char not in "\n\t" or ord(char) == 127 for char in normalized):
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
