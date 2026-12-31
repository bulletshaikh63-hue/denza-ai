"""Deterministic niche research ranking with source-backed competitor signals."""
from __future__ import annotations

import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit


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
    if (not isinstance(candidates, list) or isinstance(limit, bool) or not isinstance(limit, int)
            or not 1 <= limit <= 50 or not isinstance(niche, str)):
        raise ValueError("candidates must be a list and limit must be 1..50")
    niche_terms = _tokens(niche)
    seen = set()
    ranked = []
    for item in candidates:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "").strip()
        url = str(item.get("url") or "").strip()
        if not title or len(title) > 300 or not url or len(url) > 2048:
            continue
        try:
            parsed_url = urlsplit(url)
            valid_port = parsed_url.port is None or 1 <= parsed_url.port <= 65535
        except ValueError:
            continue
        if (parsed_url.scheme.lower() not in {"http", "https"} or not parsed_url.hostname
                or parsed_url.username or parsed_url.password or not valid_port
                or any(ord(char) < 32 for char in url)):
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


def attach_competitor_signals(candidates: list[dict], baselines: list[dict]) -> list[dict]:
    """Attach explainable public-video topic matches; never imply guaranteed demand or reach.

    A signal is included only when an official-API competitor video is marked above
    its channel's recent-video median. Matching uses shared title/summary tokens.
    """
    if not isinstance(candidates, list) or not isinstance(baselines, list):
        raise ValueError("candidates and baselines must be lists")
    signals = []
    for baseline in baselines:
        if not isinstance(baseline, dict) or not baseline.get("baseline_ready"):
            continue
        channel = baseline.get("channel") if isinstance(baseline.get("channel"), dict) else {}
        channel_name = str(channel.get("title") or baseline.get("channel_id") or "Public channel")[:200]
        videos = baseline.get("videos", [])
        if not isinstance(videos, list):
            continue
        for video in videos:
            if not isinstance(video, dict) or video.get("above_usual") is not True:
                continue
            title = str(video.get("title") or "").strip()
            terms = _tokens(title)
            if len(terms) < 2:
                continue
            signals.append({
                "channel": channel_name,
                "video_title": title[:300],
                "video_url": str(video.get("url") or ""),
                "usual_multiplier": video.get("usual_multiplier"),
                "shared_terms": terms,
                "source": "YouTube Data API v3 public video statistics",
            })

    enriched = []
    for candidate in candidates:
        if not isinstance(candidate, dict):
            continue
        candidate_terms = _tokens(str(candidate.get("title") or "") + " " + str(candidate.get("summary") or ""))
        matches = []
        for signal in signals:
            shared = sorted(candidate_terms & signal["shared_terms"])
            if len(shared) >= 2:
                matches.append({
                    "channel": signal["channel"],
                    "video_title": signal["video_title"],
                    "video_url": signal["video_url"],
                    "usual_multiplier": signal["usual_multiplier"],
                    "shared_terms": shared,
                    "source": signal["source"],
                })
        matches.sort(key=lambda item: (item["usual_multiplier"] or 0), reverse=True)
        enriched.append({
            **candidate,
            "competitor_trend_signals": matches,
            "competitor_trend_signal_count": len(matches),
            "competitor_signal_basis": "matches above-usual public competitor video titles; directional evidence only",
        })
    return enriched
