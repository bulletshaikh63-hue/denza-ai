"""Quality checks for generated carousel copy; never authorizes publishing."""
from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Any

from .carousel import CarouselDraft
from .qc import HYPE_PATTERNS


class CarouselQCError(ValueError):
    pass


def _normalized(value: str) -> str:
    return re.sub(r"\s+", " ", value.casefold()).strip()


def evaluate_carousel_draft(
    draft: CarouselDraft,
    *,
    banned_words: Sequence[str] = (),
) -> dict[str, Any]:
    """Check readability, repetition and risky claims before local rendering."""
    if not isinstance(draft, CarouselDraft) or draft.status != "approval_required":
        raise CarouselQCError("An approval-required carousel draft is required")
    if isinstance(banned_words, (str, bytes)) or not isinstance(banned_words, Sequence):
        raise CarouselQCError("banned_words must be a sequence of text values")
    if any(not isinstance(word, str) or not word.strip() or len(word) > 120 for word in banned_words):
        raise CarouselQCError("banned_words contains an invalid entry")

    checks: list[dict[str, Any]] = []
    score = 100
    seen_bodies: set[str] = set()
    all_copy = " ".join(
        f"{slide.title} {slide.body}" for slide in draft.slides
    ).casefold()

    for index, slide in enumerate(draft.slides, start=1):
        word_count = len(slide.body.split())
        readable = 3 <= word_count <= 75
        checks.append({
            "name": f"Slide {index} readability",
            "passed": readable,
            "detail": f"{word_count} body words",
        })
        if not readable:
            score -= 8

        normalized_body = _normalized(slide.body)
        if normalized_body in seen_bodies:
            checks.append({
                "name": f"Slide {index} repetition",
                "passed": False,
                "detail": "Body repeats an earlier slide",
            })
            score -= 20
        else:
            seen_bodies.add(normalized_body)

    hype_hits = [pattern for pattern in HYPE_PATTERNS if re.search(pattern, all_copy, re.I)]
    banned_hits = [word for word in banned_words if word.casefold() in all_copy]
    policy_passed = not hype_hits and not banned_hits
    checks.append({
        "name": "Policy and exaggerated-claim filter",
        "passed": policy_passed,
        "detail": "No configured banned or guarantee phrases found" if policy_passed
                  else f"Review required: {len(hype_hits) + len(banned_hits)} phrase match(es)",
    })
    if not policy_passed:
        score -= 45

    passed = score >= 70 and all(item["passed"] for item in checks)
    return {
        "score": max(0, min(100, score)),
        "passed": passed,
        "status": "approval_required",
        "publishable": False,
        "checks": checks,
        "manual_fact_check_required": True,
    }
