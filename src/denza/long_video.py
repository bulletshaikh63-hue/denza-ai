"""Upload-first long-video transcription and short-clip export.

The transcription engine is optional and loaded lazily (faster-whisper).
Clips are written to a local output directory for review; this module never
publishes or sends media to external services.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable, Iterable


class LongVideoError(RuntimeError):
    """Raised when a source video cannot be processed safely."""


@dataclass(frozen=True)
class TranscriptSegment:
    start: float
    end: float
    text: str


@dataclass(frozen=True)
class ClipWindow:
    start: float
    end: float
    score: float
    title: str


def _run(command: list[str], timeout: int = 900) -> str:
    try:
        result = subprocess.run(command, check=True, capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError as exc:
        raise LongVideoError(f"Required media tool not found: {command[0]}") from exc
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or str(exc))[-1200:]
        raise LongVideoError(f"Media command failed: {detail}") from exc
    return result.stdout


def probe_duration(video_path: str | Path) -> float:
    path = Path(video_path)
    if not path.is_file():
        raise LongVideoError(f"Video file does not exist: {path}")
    raw = _run([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(path),
    ], timeout=30).strip()
    try:
        duration = float(raw)
    except ValueError as exc:
        raise LongVideoError("Could not read source video duration.") from exc
    if duration <= 0:
        raise LongVideoError("Source video has no valid duration.")
    return duration


def transcribe_video(video_path: str | Path, model_size: str = "small",
                     language: str | None = None) -> list[TranscriptSegment]:
    """Transcribe with optional faster-whisper; install it separately when needed."""
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise LongVideoError(
            "Transcription dependency missing. Install faster-whisper in the worker environment."
        ) from exc
    model = WhisperModel(model_size, device="cpu", compute_type="int8")
    segments, _info = model.transcribe(str(video_path), language=language, vad_filter=True)
    result = []
    for item in segments:
        text = str(item.text or "").strip()
        start, end = float(item.start), float(item.end)
        if text and end > start >= 0:
            result.append(TranscriptSegment(start, end, text))
    if not result:
        raise LongVideoError("Transcription returned no speech segments.")
    return result


def _coerce_segments(items: Iterable) -> list[TranscriptSegment]:
    result = []
    for item in items:
        if isinstance(item, TranscriptSegment):
            segment = item
        elif isinstance(item, dict):
            segment = TranscriptSegment(float(item["start"]), float(item["end"]), str(item["text"]).strip())
        else:
            segment = TranscriptSegment(float(item.start), float(item.end), str(item.text).strip())
        if segment.start < 0 or segment.end <= segment.start or not segment.text:
            continue
        result.append(segment)
    return sorted(result, key=lambda s: s.start)


def _score_text(text: str) -> float:
    words = re.findall(r"[a-z0-9']+", text.lower())
    if not words:
        return 0.0
    hooks = {"why", "how", "secret", "mistake", "never", "best", "worst", "important",
             "because", "surprising", "actually", "problem", "solution", "remember"}
    questions = text.count("?")
    hook_hits = sum(1 for word in words if word in hooks)
    diversity = len(set(words)) / max(1, len(words))
    return min(10.0, hook_hits * 1.4 + questions * 1.1 + diversity * 2.0 + min(len(words), 35) / 35)


def select_clip_windows(segments: Iterable, duration: float, max_clips: int = 5,
                        min_clip_seconds: float = 20, max_clip_seconds: float = 60,
                        padding_seconds: float = 2.0) -> list[ClipWindow]:
    """Rank transcript-centered windows and avoid overlapping selected clips."""
    rows = _coerce_segments(segments)
    if not rows:
        raise LongVideoError("Transcript is empty; no clips can be selected.")
    if duration <= 0 or max_clips < 1 or min_clip_seconds < 5 or max_clip_seconds < min_clip_seconds:
        raise LongVideoError("Invalid clip-selection limits.")
    candidates = []
    target = min(max_clip_seconds, max(min_clip_seconds, 35.0))
    for index, segment in enumerate(rows):
        start = max(0.0, segment.start - padding_seconds)
        end = min(duration, max(segment.end + padding_seconds, start + min_clip_seconds))
        if end - start > max_clip_seconds:
            end = start + max_clip_seconds
        if end - start < min_clip_seconds:
            start = max(0.0, end - min_clip_seconds)
        if end - start < min_clip_seconds:
            continue
        nearby = [s.text for s in rows if s.start < end and s.end > start]
        text = " ".join(nearby)
        # Favor coherent, substantive passages; center segments create candidate windows.
        score = _score_text(text) + min(len(text.split()) / 90.0, 2.0)
        title = re.sub(r"\s+", " ", segment.text).strip()[:90] or f"Clip {index + 1}"
        candidates.append(ClipWindow(round(start, 3), round(end, 3), round(score, 3), title))
    candidates.sort(key=lambda c: (c.score, -(c.end - c.start)), reverse=True)
    selected = []
    for candidate in candidates:
        if all(candidate.end <= old.start or candidate.start >= old.end for old in selected):
            selected.append(candidate)
        if len(selected) >= max_clips:
            break
    if not selected:
        raise LongVideoError("No transcript windows met the minimum clip duration.")
    return sorted(selected, key=lambda c: c.start)


def _srt_time(seconds: float) -> str:
    ms = max(0, int(round(seconds * 1000)))
    hours, ms = divmod(ms, 3_600_000)
    minutes, ms = divmod(ms, 60_000)
    secs, ms = divmod(ms, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def write_clip_srt(segments: Iterable[TranscriptSegment], window: ClipWindow, path: Path) -> Path:
    entries = []
    for segment in segments:
        start, end = max(segment.start, window.start), min(segment.end, window.end)
        if end <= start:
            continue
        entries.append((start - window.start, end - window.start, segment.text))
    if not entries:
        raise LongVideoError("Selected clip has no subtitle entries.")
    body = []
    for index, (start, end, text) in enumerate(entries, 1):
        safe_text = re.sub(r"[\r\n]+", " ", text).strip()
        body.extend([str(index), f"{_srt_time(start)} --> {_srt_time(end)}", safe_text, ""])
    path.write_text("\n".join(body), encoding="utf-8")
    return path


def _filter_path(path: Path) -> str:
    return str(path.resolve()).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")


def export_vertical_clip(video_path: str | Path, window: ClipWindow, output_path: Path,
                         subtitle_path: Path, width: int = 1080, height: int = 1920) -> None:
    if width < 360 or height < 640 or width % 2 or height % 2:
        raise LongVideoError("Vertical export dimensions must be even and at least 360x640.")
    vf = (f"scale={width}:{height}:force_original_aspect_ratio=increase,"
          f"crop={width}:{height},fps=30,format=yuv420p,subtitles='{_filter_path(subtitle_path)}'")
    _run([
        "ffmpeg", "-y", "-v", "error", "-ss", f"{window.start:.3f}", "-i", str(video_path),
        "-t", f"{window.end - window.start:.3f}", "-map", "0:v:0", "-map", "0:a?",
        "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
        "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(output_path),
    ], timeout=1200)


def create_long_video_clips(video_path: str | Path, output_dir: str | Path,
                            transcriber: Callable | None = None, max_clips: int = 5,
                            min_clip_seconds: float = 20, max_clip_seconds: float = 60,
                            language: str | None = None, model_size: str = "small",
                            width: int = 1080, height: int = 1920) -> dict:
    """Transcribe, rank, caption and export vertical MP4 clips plus a manifest."""
    source = Path(video_path)
    if not source.is_file():
        raise LongVideoError(f"Video file does not exist: {source}")
    duration = probe_duration(source)
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    engine = transcriber or (lambda path: transcribe_video(path, model_size=model_size, language=language))
    segments = _coerce_segments(engine(source))
    if not segments:
        raise LongVideoError("Transcription returned no usable speech segments.")
    windows = select_clip_windows(segments, duration, max_clips, min_clip_seconds, max_clip_seconds)
    clips = []
    for index, window in enumerate(windows, 1):
        stem = f"clip_{index:02d}"
        srt = write_clip_srt(segments, window, output / f"{stem}.srt")
        mp4 = output / f"{stem}.mp4"
        export_vertical_clip(source, window, mp4, srt, width=width, height=height)
        clips.append({"id": stem, **asdict(window), "video": mp4.name, "captions": srt.name,
                      "status": "awaiting_human_review"})
    manifest = {"source_name": source.name, "source_duration_sec": round(duration, 3),
                "transcription_segments": len(segments), "clip_count": len(clips),
                "approval_required": True, "published": False, "clips": clips}
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest
