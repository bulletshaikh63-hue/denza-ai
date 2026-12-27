"""Batch-ingest user-owned media into the private account-scoped vault.

Each file is handled independently: one failed upload does not cancel the rest.
This stores media privately; it does not publish or share files.
"""
from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .media_storage import PrivateMediaStore


_ACCOUNT_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{1,47}$")
_MAX_BATCH_SIZE = 20


@dataclass(frozen=True)
class BatchUploadItem:
    source_name: str
    success: bool
    media_id: str = ""
    size: int = 0
    sha256: str = ""
    error: str = ""


@dataclass(frozen=True)
class BatchUploadResult:
    account_id: str
    items: tuple[BatchUploadItem, ...]
    status: str


def upload_owned_media_batch(
    paths: Sequence[str | Path],
    *,
    selected_account_id: str,
    authorized: bool,
    media_store: PrivateMediaStore,
    content_type: str = "application/octet-stream",
) -> BatchUploadResult:
    """Persist up to 20 explicitly authorized local files, preserving per-file results."""
    if authorized is not True:
        raise PermissionError("Explicit account-owner authorization is required")
    if not isinstance(selected_account_id, str) or _ACCOUNT_ID.fullmatch(selected_account_id) is None:
        raise ValueError("selected_account_id is invalid")
    if not isinstance(media_store, PrivateMediaStore):
        raise TypeError("A PrivateMediaStore is required")
    if (isinstance(paths, (str, bytes)) or not isinstance(paths, Sequence)
            or not 1 <= len(paths) <= _MAX_BATCH_SIZE):
        raise ValueError("batch must contain between 1 and 20 file paths")
    if any(not isinstance(path, (str, Path)) for path in paths):
        raise ValueError("every batch item must be a local file path")
    if not isinstance(content_type, str) or not content_type.strip():
        raise ValueError("content_type is invalid")

    items: list[BatchUploadItem] = []
    for raw_path in paths:
        source = Path(raw_path).expanduser()
        name = source.name[:180] or "media"
        try:
            record = media_store.put_file(
                selected_account_id,
                source,
                filename=name,
                content_type=content_type,
            )
            items.append(BatchUploadItem(
                source_name=name,
                success=True,
                media_id=record["id"],
                size=record["size"],
                sha256=record["sha256"],
            ))
        except FileNotFoundError:
            items.append(BatchUploadItem(source_name=name, success=False, error="source_not_found"))
        except ValueError:
            items.append(BatchUploadItem(source_name=name, success=False, error="invalid_or_oversize"))
        except OSError:
            items.append(BatchUploadItem(source_name=name, success=False, error="storage_error"))

    successes = sum(1 for item in items if item.success)
    status = "complete" if successes == len(items) else ("partial" if successes else "failed")
    return BatchUploadResult(selected_account_id, tuple(items), status)
