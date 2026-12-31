"""Analyze an authorized reference video into an original, non-copying edit brief."""
from __future__ import annotations

from pathlib import Path
import re

from .long_video import probe_duration, transcribe_video, select_clip_windows


class ReferenceAnalysisError(RuntimeError):
    pass


def analyze_reference_video(video_path: str | Path, language: str | None = None,
                            max_sections: int = 8) -> dict:
    path = Path(video_path)
    if not path.is_file():
        raise ReferenceAnalysisError("Reference video file does not exist.")
    if isinstance(max_sections, bool) or not isinstance(max_sections, int) or not 1 <= max_sections <= 12:
        raise ReferenceAnalysisError("max_sections must be an integer from 1 to 12.")
    if language is not None:
        if not isinstance(language, str) or len(language.strip()) > 32 or any(ord(char) < 32 for char in language):
            raise ReferenceAnalysisError("language must be text up to 32 characters.")
        language = language.strip() or None
    duration = probe_duration(path)
    segments = transcribe_video(path, language=language)
    windows = select_clip_windows(segments, duration, max_clips=max_sections,
                                  min_clip_seconds=5, max_clip_seconds=45)
    words = re.findall(r"[A-Za-z0-9']+", " ".join(segment.text for segment in segments))
    return {
        "source_name": path.name,
        "duration_seconds": round(duration, 2),
        "transcript_segment_count": len(segments),
        "word_count": len(words),
        "structure": [
            {"start": round(window.start, 2), "end": round(window.end, 2),
             "attention_score": round(window.score, 2), "structural_note": "Review this section for hook, explanation and payoff pacing."}
            for window in windows
        ],
        "recreation_guidance": {
            "use_original_script": True,
            "use_owned_or_licensed_media": True,
            "copy_verbatim_dialogue": False,
            "copy_exact_edit_sequence": False,
            "notes": ["Use the reference only to understand broad pacing and structure.",
                      "Write a fresh script in the selected page voice.",
                      "Replace all visuals, music and narration with owned or licensed material."]
        },
        "human_review_required": True,
    }
