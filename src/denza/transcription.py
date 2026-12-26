"""Safe adapter boundary for transcription of user-authorized local media.

No transcription provider is bundled or implied to be configured. A provider adapter
must be injected by deployment code; outputs are normalized for the clipper module.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Mapping, Any

from .clipper import Word


@dataclass(frozen=True)
class TranscriptResult:
    words: tuple[Word, ...]
    provider: str
    language: str = "und"


Transcriber = Callable[[Path], Iterable[Mapping[str, Any]]]


class TranscriptionUnavailable(RuntimeError):
    """Raised when no transcription provider has been configured."""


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
    does not download URLs, access platform accounts, or publish media.
    """
    if not authorized:
        raise PermissionError("Explicit media-owner authorization is required")
    path = Path(media_path).expanduser()
    if not path.is_file():
        raise FileNotFoundError("Authorized local media file was not found")
    if transcriber is None or not provider_name.strip():
        raise TranscriptionUnavailable("No transcription provider is configured")
    if media_duration is not None and media_duration <= 0:
        raise ValueError("media_duration must be positive")

    normalized: list[Word] = []
    previous_start = -1.0
    for item in transcriber(path):
        try:
            word = Word(
                text=str(item["text"]).strip(),
                start=float(item["start"]),
                end=float(item["end"]),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("Transcriber returned an invalid word segment") from exc
        if not word.text or word.start < 0 or word.end <= word.start:
            raise ValueError("Transcriber returned invalid timestamps or empty text")
        if word.start < previous_start:
            raise ValueError("Transcriber segments must be time ordered")
        if media_duration is not None and word.end > media_duration:
            raise ValueError("Transcriber segment exceeds media duration")
        normalized.append(word)
        previous_start = word.start

    if not normalized:
        raise ValueError("Transcriber returned no usable word segments")
    return TranscriptResult(
        words=tuple(normalized),
        provider=provider_name.strip(),
        language=language.strip() or "und",
    )
