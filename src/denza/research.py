"""Deterministic niche research ranking built on fetched RSS/news candidates."""
from __future__ import annotations

import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime


def _tokens(value: str) -> set[str]:
    return {word for word in re.findall(r"[a-z0-9]{2,}", (value or "").lower())}


def _age_hours(value: str) -> float | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        try:
            parsed = parsedate_to_datetime(value)
        except (TypeError, ValueError, OverflowError):
            return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return max(0.0, (datetime.now(timezone.utc) - parsed.astimezone(timezone.utc)).total_seconds() / 3600)


def rank_research_candidates(candidates: list[dict], niche: str, limit: int = 10) -> list[dict]:
    """Rank distinct source-backed ideas; score is a relevance/recency heuristic, not reach."""
    if not isinstance(candidates, list) or isinstance(limit, bool) or not 1 <= limit <= 50:
        raise ValueError("candidates must be a list and limit must be 1..50")
    niche_terms = _tokens(niche)
    seen = set()
    ranked = []
    for item in candidates:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "").strip()
        url = str(item.get("url") or "").strip()
        if not title or len(title) > 300 or not url:
            continue
        key = url.lower()
        if key in seen:
            continue
        seen.add(key)
        summary = str(item.get("summary") or "")[:1000]
        terms = _tokens(title + " " + summary)
        relevance = len(niche_terms & terms) / max(1, len(niche_terms))
        age = _age_hours(str(item.get("published") or ""))
        recency = 0.0 if age is None else max(0.0, 1.0 - min(age, 168.0) / 168.0)
        title_signal = min(1.0, (title.count("?") * 0.25) + (len(title.split()) / 18.0))
        score = round(60 * relevance + 25 * recency + 15 * title_signal, 2)
        ranked.append({**item, "research_score": score, "relevance_score": round(relevance, 3),
                       "recency_score": round(recency, 3), "score_basis": "source relevance + published recency + title signal"})
    return sorted(ranked, key=lambda row: row["research_score"], reverse=True)[:limit]
