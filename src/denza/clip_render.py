"""Render an editable clip draft from explicitly authorized local footage.

Uses FFmpeg directly with argument arrays (never a shell) and keeps output local.
This does not publish, upload, or bypass platform access controls.
"""
from __future__ import annotations

import json
import math
import shutil
import subprocess
from pathlib import Path

from .util import media_duration


class ClipRenderError(RuntimeError):
    """Raised when a local clip cannot be rendered or verified."""


def render_authorized_clip(
    media_path: str | Path,
    output_path: str | Path,
    *,
    authorized: bool,
    start_seconds: float,
    end_seconds: float,
    width: int = 1080,
    height: int = 1920,
    ffmpeg_bin: str = "ffmpeg",
    timeout_seconds: int = 600,
    overwrite: bool = False,
    normalize_audio: bool = False,
    remove_ranges=None,
) -> dict:
    """Trim and encode a vertical MP4 draft from an authorized local video."""
    if authorized is not True:
        raise PermissionError("Explicit media-owner authorization is required")
    for name, value in (("start_seconds", start_seconds), ("end_seconds", end_seconds)):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError(f"{name} must be a finite number")
    for name, value in (("width", width), ("height", height)):
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError(f"{name} must be an integer")
    if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, int):
        raise ValueError("timeout_seconds must be an integer")
    if not isinstance(ffmpeg_bin, str) or not ffmpeg_bin.strip():
        raise ValueError("ffmpeg_bin must be a non-empty executable name")
    if not isinstance(overwrite, bool) or not isinstance(normalize_audio, bool):
        raise ValueError("overwrite and normalize_audio must be booleans")
    if remove_ranges is not None and isinstance(remove_ranges, (str, bytes, dict)):
        raise ValueError("remove_ranges must be an iterable of timestamp pairs")
    source = Path(media_path).expanduser().resolve()
    target = Path(output_path).expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError("Authorized local source video was not found")
    if source == target:
        raise ValueError("Output path must differ from source media")
    if target.exists() and not overwrite:
        raise FileExistsError("Output already exists; choose a new path or explicitly allow overwrite")
    if not (0 <= start_seconds < end_seconds):
        raise ValueError("Clip start/end range is invalid")
    if width < 360 or height < 640 or width % 2 or height % 2:
        raise ValueError("Output dimensions must be even and at least 360x640")
    if timeout_seconds <= 0:
        raise ValueError("timeout_seconds must be positive")
    cuts = []
    for item in remove_ranges or []:
        if not isinstance(item, (tuple, list)) or len(item) != 2:
            raise ValueError("Each edit range must contain start and end")
        try:
            a, b = float(item[0]), float(item[1])
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("Edit range timestamps must be numeric") from exc
        if not math.isfinite(a) or not math.isfinite(b) or not (start_seconds <= a < b <= end_seconds):
            raise ValueError("Edit range must be finite and inside the selected clip")
        if cuts and a < cuts[-1][1]:
            raise ValueError("Edit ranges must be sorted and non-overlapping")
        cuts.append((a, b))
    binary = shutil.which(ffmpeg_bin)
    if not binary:
        raise ClipRenderError("FFmpeg is not installed or not available on PATH")

    source_duration = media_duration(source)
    if end_seconds > source_duration:
        raise ValueError("Clip end exceeds source video duration")

    target.parent.mkdir(parents=True, exist_ok=True)
    duration = end_seconds - start_seconds
    expected_duration = duration - sum(b - a for a, b in cuts)
    if expected_duration <= 0:
        raise ValueError("Edit ranges remove the entire selected clip")
    vf = (
        f"scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},fps=30,format=yuv420p"
    )
    command = [
        binary, "-y" if overwrite else "-n", "-v", "error",
        "-ss", f"{start_seconds:.3f}", "-i", str(source),
        "-t", f"{duration:.3f}",
    ]
    if cuts:
        probe = shutil.which("ffprobe")
        if not probe:
            raise ClipRenderError("FFprobe is required for transcript-guided edits")
        probe_result = subprocess.run(
            [probe, "-v", "error", "-show_entries", "stream=codec_type", "-of", "json", str(source)],
            check=True, timeout=timeout_seconds, capture_output=True, text=True,
        )
        try:
            streams = json.loads(probe_result.stdout).get("streams", [])
        except (TypeError, ValueError) as exc:
            raise ClipRenderError("FFprobe returned invalid stream metadata") from exc
        has_audio = any(stream.get("codec_type") == "audio" for stream in streams)
        relative = [(a - start_seconds, b - start_seconds) for a, b in cuts]
        # Build retained intervals and concatenate them. trim/atrim + concat is
        # more reliable than select/aselect for timestamped audio/video streams.
        retained = []
        cursor = 0.0
        for cut_start, cut_end in relative:
            if cut_start > cursor:
                retained.append((cursor, cut_start))
            cursor = cut_end
        if cursor < duration:
            retained.append((cursor, duration))
        if not retained:
            raise ValueError("Edit ranges remove the entire selected clip")
        filters = []
        video_labels = []
        audio_labels = []
        for index, (keep_start, keep_end) in enumerate(retained):
            vlabel = f"v{index}"
            filters.append(
                f"[0:v:0]trim=start={keep_start:.6f}:end={keep_end:.6f},"
                f"setpts=PTS-STARTPTS[{vlabel}]"
            )
            video_labels.append(f"[{vlabel}]")
            if has_audio:
                alabel = f"a{index}"
                filters.append(
                    f"[0:a:0]atrim=start={keep_start:.6f}:end={keep_end:.6f},"
                    f"asetpts=PTS-STARTPTS[{alabel}]"
                )
                audio_labels.append(f"[{alabel}]")
        filters.append(
            "".join(video_labels) + f"concat=n={len(retained)}:v=1:a=0,"
            f"{vf},setpts=N/(30*TB)[vout]"
        )
        if has_audio:
            audio_filter = "".join(audio_labels) + f"concat=n={len(retained)}:v=0:a=1"
            if normalize_audio:
                audio_filter += ",loudnorm=I=-16:TP=-1.5:LRA=11"
            filters.append(audio_filter + "[aout]")
        command.extend(["-filter_complex", ";".join(filters), "-map", "[vout]"])
        if has_audio:
            command.extend(["-map", "[aout]"])
    else:
        command.extend(["-map", "0:v:0", "-map", "0:a:0?", "-vf", vf])
        if normalize_audio:
            command.extend(["-af", "loudnorm=I=-16:TP=-1.5:LRA=11"])
    command.extend([
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
        "-r", "30", "-c:a", "aac", "-b:a", "128k",
        "-movflags", "+faststart", str(target),
    ])
    try:
        subprocess.run(command, check=True, timeout=timeout_seconds, capture_output=True)
        if not target.is_file() or target.stat().st_size <= 0:
            raise ClipRenderError("FFmpeg completed without producing an MP4")
        rendered_duration = media_duration(target)
        if rendered_duration <= 0 or abs(rendered_duration - expected_duration) > 1.0:
            raise ClipRenderError("Rendered MP4 duration failed verification")
    except Exception:
        target.unlink(missing_ok=True)
        raise

    return {
        "video_path": str(target),
        "duration_sec": round(rendered_duration, 2),
        "resolution": f"{width}x{height}",
        "status": "draft_approval_required",
        "published": False,
        "audio_normalization_requested": bool(normalize_audio),
        "edit_ranges_applied": len(cuts),
    }
