"""Upload-first long-video transcription and short-clip export.

The transcription engine is optional and loaded lazily (faster-whisper).
Clips are written to a local output directory for review; this module never
publishes or sends media to external services.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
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


@lru_cache(maxsize=2)
def _load_whisper_model(model_size: str):
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise LongVideoError(
            "Transcription dependency missing. Install faster-whisper in the worker environment."
        ) from exc
    return WhisperModel(model_size, device="cpu", compute_type="int8")


def transcribe_video(video_path: str | Path, model_size: str = "small",
                     language: str | None = None) -> list[TranscriptSegment]:
    """Transcribe with a cached faster-whisper model for repeated segment jobs."""
    model = _load_whisper_model(model_size)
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


def trim_silent_edges(segments: Iterable, window: ClipWindow, padding_seconds: float = 0.25,
                      minimum_seconds: float = 5.0) -> ClipWindow:
    """Trim transcript-confirmed quiet head/tail while preserving subtitle timing."""
    rows = [segment for segment in _coerce_segments(segments)
            if segment.end > window.start and segment.start < window.end]
    if not rows:
        return window
    start = max(window.start, min(item.start for item in rows) - max(0.0, padding_seconds))
    end = min(window.end, max(item.end for item in rows) + max(0.0, padding_seconds))
    if end - start < minimum_seconds:
        return window
    return ClipWindow(round(start, 3), round(end, 3), window.score, window.title)


def _srt_time(seconds: float) -> str:
    ms = max(0, int(round(seconds * 1000)))
    hours, ms = divmod(ms, 3_600_000)
    minutes, ms = divmod(ms, 60_000)
    secs, ms = divmod(ms, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def build_keep_intervals(duration: float, silence_intervals: Iterable[tuple[float, float]],
                        minimum_keep_seconds: float = 0.18) -> list[tuple[float, float]]:
    """Return the non-silent timeline complement, relative to a clip."""
    if duration <= 0:
        return []
    silences = []
    for start, end in silence_intervals:
        left, right = max(0.0, float(start)), min(duration, float(end))
        if right > left:
            silences.append((left, right))
    silences.sort()
    merged = []
    for start, end in silences:
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    keep = []
    cursor = 0.0
    for start, end in merged:
        if start - cursor >= minimum_keep_seconds:
            keep.append((round(cursor, 3), round(start, 3)))
        cursor = max(cursor, end)
    if duration - cursor >= minimum_keep_seconds:
        keep.append((round(cursor, 3), round(duration, 3)))
    return keep or [(0.0, round(duration, 3))]


def detect_silence_intervals(video_path: str | Path, window: ClipWindow,
                             noise_db: float = -35.0, minimum_silence_seconds: float = 0.65
                             ) -> list[tuple[float, float]] | None:
    """Detect audio silence with FFmpeg; None means no usable audio stream."""
    duration = window.end - window.start
    command = [
        "ffmpeg", "-hide_banner", "-nostats", "-ss", f"{window.start:.3f}",
        "-t", f"{duration:.3f}", "-i", str(video_path), "-map", "0:a:0",
        "-af", f"silencedetect=noise={noise_db}dB:d={minimum_silence_seconds}",
        "-f", "null", "-",
    ]
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=180, check=False)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return None
    if result.returncode != 0:
        return None
    log = (result.stderr or "") + "\n" + (result.stdout or "")
    starts = re.findall(r"silence_start:\s*([0-9.]+)", log)
    ends = re.findall(r"silence_end:\s*([0-9.]+)", log)
    intervals = []
    pending = None
    end_index = 0
    for start_text in starts:
        start = max(0.0, min(duration, float(start_text)))
        pending = start
        while end_index < len(ends):
            end = max(0.0, min(duration, float(ends[end_index])))
            end_index += 1
            if end > start:
                intervals.append((start, end))
                pending = None
                break
    if pending is not None and duration > pending:
        intervals.append((pending, duration))
    return intervals


def write_clip_srt(segments: Iterable[TranscriptSegment], window: ClipWindow, path: Path,
                   keep_intervals: list[tuple[float, float]] | None = None) -> Path:
    entries = []
    duration = window.end - window.start
    keep = keep_intervals or [(0.0, duration)]
    rows = _coerce_segments(segments)
    elapsed = 0.0
    for keep_start, keep_end in keep:
        for segment in rows:
            start = max(segment.start, window.start + keep_start)
            end = min(segment.end, window.start + keep_end)
            if end <= start:
                continue
            mapped_start = elapsed + (start - (window.start + keep_start))
            mapped_end = elapsed + (end - (window.start + keep_start))
            entries.append((mapped_start, mapped_end, segment.text))
        elapsed += keep_end - keep_start
    entries.sort(key=lambda item: item[0])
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


def _build_crop_x_expression(points: list[tuple[float, float]], max_x: float) -> str:
    """Build a time-interpolated FFmpeg crop expression from face-center samples."""
    if not points:
        return f"{max(0.0, max_x / 2):.3f}"
    ordered = sorted((max(0.0, float(t)), min(max(0.0, float(x)), max_x)) for t, x in points)
    expression = f"{ordered[-1][1]:.3f}"
    for index in range(len(ordered) - 2, -1, -1):
        t0, x0 = ordered[index]
        t1, x1 = ordered[index + 1]
        if t1 <= t0:
            continue
        linear = f"({x0:.3f}+({x1 - x0:.3f})*(t-{t0:.3f})/{t1 - t0:.3f})"
        expression = f"if(lt(t\\,{t1:.3f})\\,{linear}\\,{expression})"
    return expression


def _face_crop_expression(video_path: str | Path, window: ClipWindow, crop_width: float) -> str | None:
    """Sample face centers with OpenCV; return None to use the safe center-crop fallback."""
    try:
        import cv2
    except ImportError:
        return None
    capture = cv2.VideoCapture(str(video_path))
    if not capture.isOpened():
        capture.release()
        return None
    try:
        frame_width = float(capture.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        if frame_width <= crop_width or frame_width <= 0:
            return None
        classifier_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        classifier = cv2.CascadeClassifier(classifier_path)
        if classifier.empty():
            return None
        duration = max(0.0, window.end - window.start)
        sample_times = []
        current = 0.0
        while current < duration:
            sample_times.append(current)
            current += 1.5
        sample_times.append(duration)
        max_x = frame_width - crop_width
        points = []
        for relative_time in sorted(set(sample_times)):
            capture.set(cv2.CAP_PROP_POS_MSEC, (window.start + relative_time) * 1000.0)
            ok, frame = capture.read()
            if not ok:
                continue
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = classifier.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=4, minSize=(48, 48))
            if len(faces):
                x, y, face_w, face_h = max(faces, key=lambda item: int(item[2]) * int(item[3]))
                center = float(x) + float(face_w) / 2.0
                crop_x = min(max(0.0, center - crop_width / 2.0), max_x)
            else:
                crop_x = max_x / 2.0
            points.append((relative_time, crop_x))
        if len(points) < 2 or all(abs(point[1] - max_x / 2.0) < 1.0 for point in points):
            return None
        return _build_crop_x_expression(points, max_x)
    finally:
        capture.release()


def export_vertical_clip(video_path: str | Path, window: ClipWindow, output_path: Path,
                         subtitle_path: Path, width: int = 1080, height: int = 1920,
                         smart_reframe: bool = True,
                         keep_intervals: list[tuple[float, float]] | None = None) -> None:
    if width < 360 or height < 640 or width % 2 or height % 2:
        raise LongVideoError("Vertical export dimensions must be even and at least 360x640.")
    crop_expression = None
    if smart_reframe:
        try:
            import cv2
            capture = cv2.VideoCapture(str(video_path))
            source_height = float(capture.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
            capture.release()
            if source_height > 0:
                crop_expression = _face_crop_expression(video_path, window, source_height * 9.0 / 16.0)
        except (ImportError, AttributeError):
            crop_expression = None
    if crop_expression:
        base_video_filter = (f"setpts=PTS-STARTPTS,crop=w='ih*9/16':h=ih:x='{crop_expression}':y=0:eval=frame,"
                             f"scale={width}:{height},fps=30,format=yuv420p")
    else:
        base_video_filter = (f"setpts=PTS-STARTPTS,scale={width}:{height}:force_original_aspect_ratio=increase,"
                             f"crop={width}:{height},fps=30,format=yuv420p")
    duration = window.end - window.start
    keep = keep_intervals or [(0.0, duration)]
    keep = [(max(0.0, start), min(duration, end)) for start, end in keep if end > start]
    if not keep:
        keep = [(0.0, duration)]
    if len(keep) == 1 and keep[0][0] <= 0.001 and keep[0][1] >= duration - 0.001:
        vf = base_video_filter + f",subtitles='{_filter_path(subtitle_path)}'"
        _run([
            "ffmpeg", "-y", "-v", "error", "-ss", f"{window.start:.3f}", "-i", str(video_path),
            "-t", f"{duration:.3f}", "-map", "0:v:0", "-map", "0:a?",
            "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
            "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(output_path),
        ], timeout=1200)
        return

    graph = []
    video_labels = []
    audio_labels = []
    if len(keep) > 1:
        graph.append("[0:v]split=" + str(len(keep)) + "".join(f"[vsrc{i}]" for i in range(len(keep))))
        graph.append("[0:a]asplit=" + str(len(keep)) + "".join(f"[asrc{i}]" for i in range(len(keep))))
    for index, (start, end) in enumerate(keep):
        source_v = f"[vsrc{index}]" if len(keep) > 1 else "[0:v]"
        source_a = f"[asrc{index}]" if len(keep) > 1 else "[0:a]"
        graph.append(f"{source_v}{base_video_filter},trim=start={start:.3f}:end={end:.3f},setpts=PTS-STARTPTS[v{index}]")
        graph.append(f"{source_a}asetpts=PTS-STARTPTS,atrim=start={start:.3f}:end={end:.3f},asetpts=PTS-STARTPTS[a{index}]")
        video_labels.append(f"[v{index}]")
        audio_labels.append(f"[a{index}]")
    if len(keep) > 1:
        graph.append("".join(video_labels) + f"concat=n={len(keep)}:v=1:a=0[vcat]")
        graph.append("".join(audio_labels) + f"concat=n={len(keep)}:v=0:a=1[aout]")
    else:
        graph.append("[v0]null[vcat]")
        graph.append("[a0]anull[aout]")
    graph.append(f"[vcat]subtitles='{_filter_path(subtitle_path)}'[vout]")
    _run([
        "ffmpeg", "-y", "-v", "error", "-ss", f"{window.start:.3f}", "-i", str(video_path),
        "-t", f"{duration:.3f}", "-filter_complex", ";".join(graph),
        "-map", "[vout]", "-map", "[aout]", "-c:v", "libx264", "-preset", "veryfast",
        "-crf", "23", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
        str(output_path),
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
    windows = [trim_silent_edges(segments, window) for window in
               select_clip_windows(segments, duration, max_clips, min_clip_seconds, max_clip_seconds)]
    from .semantic_highlights import rank_semantic_highlights
    semantic = rank_semantic_highlights(windows, segments)
    windows = semantic["windows"]
    clips = []
    for index, window in enumerate(windows, 1):
        stem = f"clip_{index:02d}"
        silence = detect_silence_intervals(source, window)
        keep_intervals = build_keep_intervals(window.end - window.start, silence) if silence is not None else None
        srt = write_clip_srt(segments, window, output / f"{stem}.srt", keep_intervals=keep_intervals)
        mp4 = output / f"{stem}.mp4"
        export_vertical_clip(source, window, mp4, srt, width=width, height=height,
                             keep_intervals=keep_intervals)
        clips.append({"id": stem, **asdict(window), "video": mp4.name, "captions": srt.name,
                      "semantic_reason": semantic["reasons"][index - 1],
                      "ranking_provider": semantic["provider"],
                      "status": "awaiting_human_review"})
    manifest = {"source_name": source.name, "source_duration_sec": round(duration, 3),
                "transcription_segments": len(segments), "clip_count": len(clips),
                "highlight_ranking_provider": semantic["provider"],
                "approval_required": True, "published": False, "clips": clips}
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest

def process_live_segment_incremental(source: str | Path, output_dir: str | Path,
                                        segment_index: int, language: str | None = None,
                                        model_size: str = "small") -> dict:
    """Transcribe and render one finalized live segment while capture continues."""
    source = Path(source)
    segment_output = Path(output_dir) / f"segment_{segment_index:03d}"
    segment_output.mkdir(parents=True, exist_ok=True)
    manifest = create_long_video_clips(source, segment_output, max_clips=1,
                                       language=language, model_size=model_size)
    clips = []
    for clip in manifest.get("clips", []):
        item = dict(clip)
        item["id"] = f"segment_{segment_index:03d}_{clip.get('id', 'clip')}"
        item["video"] = f"segment_{segment_index:03d}/{clip['video']}"
        item["captions"] = f"segment_{segment_index:03d}/{clip['captions']}"
        item["source_segment"] = source.name
        clips.append(item)
    (segment_output / "manifest.json").unlink(missing_ok=True)
    return {
        "source_segment": source.name,
        "source_duration_sec": float(manifest.get("source_duration_sec", 0)),
        "transcription_segments": int(manifest.get("transcription_segments", 0)),
        "clips": clips,
    }


def finalize_incremental_live_manifest(segment_results: Iterable[dict],
                                       output_dir: str | Path, max_clips: int = 5) -> dict:
    """Rank incrementally processed segment results into one review manifest."""
    if not 1 <= int(max_clips) <= 5:
        raise LongVideoError("max_clips must be between 1 and 5.")
    results = list(segment_results)
    candidates = [clip for result in results for clip in result.get("clips", [])]
    candidates.sort(key=lambda item: float(item.get("score", 0)), reverse=True)
    selected = candidates[:int(max_clips)]
    output = Path(output_dir)
    selected_paths = {item["video"] for item in selected} | {item["captions"] for item in selected}
    for item in output.glob("segment_*/*"):
        relative = item.relative_to(output).as_posix()
        if item.is_file() and item.name != "manifest.json" and relative not in selected_paths:
            item.unlink(missing_ok=True)
    if not selected:
        raise LongVideoError("No speech clips could be selected from the captured live segments.")
    result = {
        "source_name": "authorized-live-hls",
        "source_segments": [item["source_segment"] for item in results],
        "source_duration_sec": round(sum(float(item.get("source_duration_sec", 0)) for item in results), 3),
        "transcription_segments": sum(int(item.get("transcription_segments", 0)) for item in results),
        "clip_count": len(selected),
        "approval_required": True,
        "published": False,
        "clips": selected,
    }
    (output / "manifest.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


def create_live_segment_clips(segment_paths: Iterable[str | Path], output_dir: str | Path,
                              max_clips: int = 5, language: str | None = None,
                              model_size: str = "small") -> dict:
    """Process rolling live segments and rank a bounded set of clips for human review."""
    paths = sorted(Path(item) for item in segment_paths if Path(item).is_file())
    if not paths:
        raise LongVideoError("No captured live segments were found.")
    if not 1 <= int(max_clips) <= 5:
        raise LongVideoError("max_clips must be between 1 and 5.")
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    candidates = []
    total_duration = 0.0
    total_transcript_segments = 0
    processed_segments = []
    for index, source in enumerate(paths):
        segment_output = output / f"segment_{index:03d}"
        try:
            manifest = create_long_video_clips(
                source, segment_output, max_clips=1, language=language, model_size=model_size
            )
        except LongVideoError:
            continue
        total_duration += float(manifest.get("source_duration_sec", 0))
        total_transcript_segments += int(manifest.get("transcription_segments", 0))
        processed_segments.append(source.name)
        for clip in manifest.get("clips", []):
            item = dict(clip)
            item["id"] = f"segment_{index:03d}_{clip.get('id', 'clip')}"
            item["video"] = f"segment_{index:03d}/{clip['video']}"
            item["captions"] = f"segment_{index:03d}/{clip['captions']}"
            candidates.append(item)
        (segment_output / "manifest.json").unlink(missing_ok=True)
    candidates.sort(key=lambda item: float(item.get("score", 0)), reverse=True)
    selected = candidates[:int(max_clips)]
    selected_paths = {item["video"] for item in selected} | {item["captions"] for item in selected}
    for item in output.glob("segment_*/*"):
        relative = item.relative_to(output).as_posix()
        if item.is_file() and item.name != "manifest.json" and relative not in selected_paths:
            item.unlink(missing_ok=True)
    if not selected:
        raise LongVideoError("No speech clips could be selected from the captured live segments.")
    result = {
        "source_name": "authorized-live-hls",
        "source_segments": processed_segments,
        "source_duration_sec": round(total_duration, 3),
        "transcription_segments": total_transcript_segments,
        "clip_count": len(selected),
        "approval_required": True,
        "published": False,
        "clips": selected,
    }
    (output / "manifest.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return result

