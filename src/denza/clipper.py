"""Transcript-first clip candidate ranking for user-owned/authorized media.

This module does not download media or claim to understand pixels/audio. It consumes
word-level transcript segments supplied by an authorized transcription stage. A
configured semantic judge can be injected to score narrative coherence; without
one, results are explicitly marked heuristic and must remain drafts.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable, Iterable, Optional


@dataclass(frozen=True)
class Word:
    text: str
    start: float
    end: float


@dataclass(frozen=True)
class ClipCandidate:
    start: float
    end: float
    transcript: str
    score: float
    reasons: tuple[str, ...]
    scoring_mode: str = "heuristic"
    semantic_reason: str = ""


SemanticJudge = Callable[[str, float, float], tuple[float, str]]


def _clean_words(words: Iterable[Word]) -> list[Word]:
    clean = []
    last_start = -1.0
    for item in words:
        text = str(item.text).strip()
        start, end = float(item.start), float(item.end)
        if not text or start < 0 or end <= start or start < last_start:
            continue
        clean.append(Word(text=text, start=start, end=end))
        last_start = start
    return clean


def _sentences(words: list[Word]) -> list[list[Word]]:
    groups, current = [], []
    for word in words:
        current.append(word)
        if re.search(r"[.!?][\"')\]]*$", word.text):
            groups.append(current)
            current = []
    if current:
        groups.append(current)
    return groups


def _heuristic_score(text: str, duration: float, target_terms: tuple[str, ...]) -> tuple[float, list[str]]:
    lower = text.lower()
    reasons = []
    score = 45.0
    hook_terms = ("why", "how", "mistake", "secret", "stop", "because", "here's", "dekho", "kyun", "kaise")
    if any(re.search(r"\\b" + re.escape(term) + r"\\b", lower) for term in hook_terms):
        score += 12
        reasons.append("opening contains a hook cue")
    if "?" in text[:120]:
        score += 6
        reasons.append("opens with a question")
    if any(term.lower() in lower for term in target_terms if term.strip()):
        score += 10
        reasons.append("matches configured topic terms")
    if re.search(r"\\b(so|therefore|isliye|matlab|because|result)\\b", lower):
        score += 7
        reasons.append("contains an explanation or transition")
    if re.search(r"[.!?][\"')\]]*$", text.strip()):
        score += 7
        reasons.append("ends at a sentence boundary")
    if 20 <= duration <= 55:
        score += 8
        reasons.append("duration is in the preferred short-form range")
    elif duration < 12 or duration > 75:
        score -= 12
        reasons.append("duration is outside the preferred range")
    word_count = len(text.split())
    density = word_count / max(duration, 1.0)
    if 1.5 <= density <= 4.0:
        score += 5
        reasons.append("speech density is suitable")
    return max(0.0, min(100.0, score)), reasons


def rank_clip_candidates(
    transcript_words: Iterable[Word],
    *,
    min_duration: float = 15.0,
    max_duration: float = 60.0,
    target_terms: Iterable[str] = (),
    semantic_judge: Optional[SemanticJudge] = None,
    limit: int = 10,
) -> list[ClipCandidate]:
    """Rank transcript windows; a semantic judge is optional and must be configured.

    The callback receives (transcript, start, end) and returns (0..100, reason).
    Candidate times are relative to the supplied media timeline. No source media
    is fetched, modified, or published by this function.
    """
    if min_duration <= 0 or max_duration < min_duration:
        raise ValueError("Invalid clip duration bounds")
    words = _clean_words(transcript_words)
    if not words:
        return []
    groups = _sentences(words)
    candidates: list[ClipCandidate] = []
    terms = tuple(str(t).strip() for t in target_terms if str(t).strip())

    for left in range(len(groups)):
        selected: list[Word] = []
        for right in range(left, len(groups)):
            selected.extend(groups[right])
            start, end = selected[0].start, selected[-1].end
            duration = end - start
            if duration > max_duration:
                break
            if duration < min_duration:
                continue
            text = " ".join(w.text for w in selected).strip()
            score, reasons = _heuristic_score(text, duration, terms)
            mode, semantic_reason = "heuristic", ""
            if semantic_judge is not None:
                try:
                    model_score, semantic_reason = semantic_judge(text, start, end)
                    model_score = max(0.0, min(100.0, float(model_score)))
                    score = round(score * 0.35 + model_score * 0.65, 2)
                    mode = "hybrid"
                    if semantic_reason:
                        reasons.append("semantic judge: " + str(semantic_reason)[:240])
                except Exception as exc:
                    reasons.append("semantic judge unavailable: " + type(exc).__name__)
            candidates.append(ClipCandidate(
                start=round(start, 3), end=round(end, 3), transcript=text,
                score=round(score, 2), reasons=tuple(reasons),
                scoring_mode=mode, semantic_reason=semantic_reason,
            ))

    candidates.sort(key=lambda c: (c.score, c.end - c.start), reverse=True)
    unique, seen = [], set()
    for candidate in candidates:
        key = (round(candidate.start, 1), round(candidate.end, 1))
        if key in seen:
            continue
        seen.add(key)
        unique.append(candidate)
        if len(unique) >= max(1, int(limit)):
            break
    return unique
