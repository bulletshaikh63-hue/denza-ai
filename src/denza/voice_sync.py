"""Voiceover/video synchronization helpers with deterministic FFmpeg muxing."""
from __future__ import annotations

import subprocess
from pathlib import Path


class VoiceSyncError(RuntimeError):
    pass


def mux_voiceover(video_path: str | Path, audio_path: str | Path, output_path: str | Path) -> Path:
    video, audio, output = Path(video_path), Path(audio_path), Path(output_path)
    if not video.is_file() or not audio.is_file():
        raise VoiceSyncError("Both video and voiceover audio files must exist.")
    if video.resolve() == output.resolve() or audio.resolve() == output.resolve():
        raise VoiceSyncError("Output must be a separate file.")
    output.parent.mkdir(parents=True, exist_ok=True)
    command = ["ffmpeg", "-y", "-i", str(video), "-i", str(audio), "-map", "0:v:0",
               "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-shortest", "-movflags",
               "+faststart", str(output)]
    try:
        subprocess.run(command, check=True, capture_output=True, text=True, timeout=900)
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        detail = getattr(exc, "stderr", "") or str(exc)
        raise VoiceSyncError("Voiceover mux failed: " + str(detail)[-600:]) from exc
    if not output.is_file() or output.stat().st_size == 0:
        raise VoiceSyncError("FFmpeg did not create a valid output file.")
    return output
