"""Atomic, content-addressed checkpoints for incremental live-video processing."""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path


class LiveCheckpointError(RuntimeError):
    """Raised when a live-processing checkpoint is malformed or unsafe."""


def segment_fingerprint(path: str | Path) -> str:
    source = Path(path)
    digest = hashlib.sha256()
    with source.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_checkpoint(path: str | Path) -> dict:
    target = Path(path)
    if not target.exists():
        return {"version": 1, "segments": {}}
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise LiveCheckpointError(f"Could not read live-processing checkpoint: {exc}") from exc
    if not isinstance(data, dict) or data.get("version") != 1 or not isinstance(data.get("segments"), dict):
        raise LiveCheckpointError("Live-processing checkpoint has an unsupported format.")
    return data


def _atomic_write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def completed_result(checkpoint: dict, source: str | Path, output_dir: str | Path) -> dict | None:
    source = Path(source)
    entry = checkpoint["segments"].get(source.name)
    if not isinstance(entry, dict) or entry.get("status") != "completed":
        return None
    try:
        if entry.get("sha256") != segment_fingerprint(source):
            return None
        result = entry["result"]
        output = Path(output_dir).resolve()
        for clip in result.get("clips", []):
            for field in ("video", "captions"):
                relative = Path(clip[field])
                candidate = (output / relative).resolve()
                if output not in candidate.parents or not candidate.is_file():
                    return None
        return result
    except (KeyError, OSError, TypeError, ValueError):
        return None


def save_completed_segment(checkpoint_path: str | Path, source: str | Path, result: dict) -> dict:
    target = Path(checkpoint_path)
    checkpoint = load_checkpoint(target)
    source = Path(source)
    checkpoint["segments"][source.name] = {
        "status": "completed",
        "sha256": segment_fingerprint(source),
        "result": result,
    }
    _atomic_write(target, checkpoint)
    return checkpoint


def save_failed_segment(checkpoint_path: str | Path, source: str | Path, error: str) -> dict:
    target = Path(checkpoint_path)
    checkpoint = load_checkpoint(target)
    name = Path(source).name
    previous = checkpoint["segments"].get(name, {})
    checkpoint["segments"][name] = {
        "status": "failed",
        "attempts": int(previous.get("attempts", 0)) + 1,
        "last_error": str(error)[:1000],
    }
    _atomic_write(target, checkpoint)
    return checkpoint
