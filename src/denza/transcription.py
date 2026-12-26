"""Safe adapter boundary for transcription of user-authorized local media.

No transcription provider is bundled or implied to be configured. A provider adapter
must be injected by deployment code; outputs are normalized for the clipper module.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Mapping, Any

from .clipper import Word


MAX_TRANSCRIPT_SEGMENTS = 50_000
MAX_SEGMENT_TEXT_CHARS = 1_000
MAX_TRANSCRIPT_TEXT_CHARS = 2_000_000
MAX_PROVIDER_NAME_CHARS = 100
MAX_LANGUAGE_TAG_CHARS = 35


@dataclass(frozen=True)
class TranscriptResult:
    words: tuple[Word, ...]
    provider: str
    language: str = "und"


Transcriber = Callable[[Path], Iterable[Mapping[str, Any]]]


class TranscriptionUnavailable(RuntimeError):
    """Raised when no transcription provider has been configured."""


def _finite_number(value: Any, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"Transcriber returned an invalid {field}")
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"Transcriber returned a non-finite {field}")
    return result


def transcribe_authorized_media(
    media_path: str | Path,
    *,
    authorized: bool,
    transcriber: Transcriber | None = None,
    provider_name: str = "",
    language: str = "und",
    media_duration: float | None = None,
) -> TranscriptResult:
    """Transcribe an existing local file only after explicit authorization.

    The injected adapter yields mappings with text/start/end fields. This function
    does not download URLs, access platform accounts, or publish media. Adapter
    output is bounded and strictly typed before it reaches downstream clip logic.
    """
    if authorized is not True:
        raise PermissionError("Explicit media-owner authorization is required")
    if not isinstance(provider_name, str) or not provider_name.strip():
        raise TranscriptionUnavailable("No transcription provider is configured")
    provider = provider_name.strip()
    if len(provider) > MAX_PROVIDER_NAME_CHARS:
        raise ValueError("provider_name exceeds the supported length")
    if not isinstance(language, str):
        raise ValueError("language must be a string")
    language_value = language.strip() or "und"
    if len(language_value) > MAX_LANGUAGE_TAG_CHARS:
        raise ValueError("language exceeds the supported length")
    if media_duration is not None:
        media_duration = _finite_number(media_duration, "media_duration")
        if media_duration <= 0:
            raise ValueError("media_duration must be positive")

    path = Path(media_path).expanduser()
    if not path.is_file():
        raise FileNotFoundError("Authorized local media file was not found")
    if transcriber is None:
        raise TranscriptionUnavailable("No transcription provider is configured")

    segments = transcriber(path)
    if segments is None:
        raise ValueError("Transcriber returned no usable word segments")

    normalized: list[Word] = []
    previous_start = -1.0
    total_text_chars = 0
    for index, item in enumerate(segments):
        if index >= MAX_TRANSCRIPT_SEGMENTS:
            raise ValueError("Transcriber exceeded the segment processing limit")
        if not isinstance(item, Mapping):
            raise ValueError("Transcriber returned an invalid word segment")
        text_value = item.get("text")
        if not isinstance(text_value, str):
            raise ValueError("Transcriber returned an invalid segment text")
        text_value = text_value.strip()
        if not text_value or len(text_value) > MAX_SEGMENT_TEXT_CHARS:
            raise ValueError("Transcriber returned empty or oversized segment text")
        total_text_chars += len(text_value)
        if total_text_chars > MAX_TRANSCRIPT_TEXT_CHARS:
            raise ValueError("Transcriber exceeded the transcript text limit")

        start = _finite_number(item.get("start"), "segment start")
        end = _finite_number(item.get("end"), "segment end")
        if start < 0 or end <= start:
            raise ValueError("Transcriber returned invalid timestamps or empty text")
        if start < previous_start:
            raise ValueError("Transcriber segments must be time ordered")
        if media_duration is not None and end > media_duration:
            raise ValueError("Transcriber segment exceeds media duration")
        normalized.append(Word(text=text_value, start=start, end=end))
        previous_start = start

    if not normalized:
        raise ValueError("Transcriber returned no usable word segments")
    return TranscriptResult(
        words=tuple(normalized),
        provider=provider,
        language=language_value,
    )
