"""Private local media vault with opaque keys and explicit access checks.

The default filesystem backend is private to the worker but ephemeral on hosted CI
runners. Production deployments must mount a persistent private volume or inject a
durable storage adapter; this module never emits public URLs.
"""
from __future__ import annotations

import os
import re
import shutil
import tempfile
from pathlib import Path
from typing import Callable

_JOB_ID = re.compile(r"^[A-Za-z0-9_-]{1,100}$")


class MediaAccessError(PermissionError):
    """Raised when a caller cannot access a private media object."""


def _job_id(value: str) -> str:
    if not isinstance(value, str) or not _JOB_ID.fullmatch(value):
        raise ValueError("Invalid media job ID")
    return value


def media_vault_root(default_root: str | Path) -> Path:
    """Resolve the private vault path; hosts may point this at a persistent mount.

    Durability depends on the deployment mounting persistent storage at this path.
    Setting the variable alone does not make an ephemeral runner durable.
    """
    configured = os.environ.get("DENZA_MEDIA_ROOT", "").strip()
    return Path(configured).expanduser().resolve() if configured else Path(default_root).expanduser().resolve()


def store_job_media(source_path: str | Path, vault_root: str | Path,
                    job_id: str) -> dict:
    """Copy a rendered file into a private vault using atomic replacement."""
    key = _job_id(job_id)
    source_input = Path(source_path).expanduser()
    if source_input.is_symlink():
        raise FileNotFoundError("Symbolic-link source media is not accepted")
    source = source_input.resolve()
    if not source.is_file():
        raise FileNotFoundError("Rendered media file is unavailable")
    root = Path(vault_root).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        root.chmod(0o700)
    except OSError:
        pass
    target_dir = root / key
    if target_dir.is_symlink():
        raise MediaAccessError("Symbolic-link job directories are not permitted")
    target_dir.mkdir(mode=0o700, exist_ok=True)
    target_dir = target_dir.resolve()
    if root not in target_dir.parents:
        raise MediaAccessError("Job storage escaped the private vault")
    target = target_dir / "reel.mp4"
    if target.exists() or target.is_symlink():
        raise FileExistsError("Media already exists for this job")
    fd, temp_name = tempfile.mkstemp(prefix=".upload-", suffix=".tmp", dir=target_dir)
    os.close(fd)
    temp = Path(temp_name)
    try:
        shutil.copyfile(source, temp)
        if temp.stat().st_size <= 0:
            raise ValueError("Media file is empty")
        try:
            temp.chmod(0o600)
        except OSError:
            pass
        os.replace(temp, target)
    finally:
        temp.unlink(missing_ok=True)
    return {
        "media_key": f"jobs/{key}/reel.mp4",
        "size_bytes": target.stat().st_size,
        "storage": "private_filesystem",
        "public_url": None,
    }


def open_job_media(vault_root: str | Path, job_id: str, *,
                   account_id: str, authorize: Callable[[str, str], bool]) -> Path:
    """Resolve a job file only after the caller's account authorization passes."""
    key = _job_id(job_id)
    if not isinstance(account_id, str) or not account_id.strip() or not callable(authorize):
        raise MediaAccessError("A valid account and authorization policy are required")
    try:
        allowed = authorize(account_id, key)
    except Exception as exc:
        raise MediaAccessError("Media authorization check failed") from exc
    if allowed is not True:
        raise MediaAccessError("Account is not authorized to access this media")
    root = Path(vault_root).expanduser().resolve()
    candidate = root / key / "reel.mp4"
    if candidate.is_symlink():
        raise MediaAccessError("Symbolic-link media paths are not permitted")
    resolved = candidate.resolve()
    if root not in resolved.parents or not resolved.is_file():
        raise FileNotFoundError("Private media was not found")
    return resolved


def job_media_path(default_root: str | Path, job_id: str) -> Path:
    """Resolve one private job video under the configured vault, rejecting symlinks."""
    key = _job_id(job_id)
    root = media_vault_root(default_root)
    job_dir = root / key
    target = job_dir / "reel.mp4"
    if job_dir.is_symlink() or target.is_symlink():
        raise MediaAccessError("Symbolic-link media paths are not permitted")
    resolved = target.resolve()
    if root not in resolved.parents:
        raise MediaAccessError("Job media escaped the private vault")
    return target
