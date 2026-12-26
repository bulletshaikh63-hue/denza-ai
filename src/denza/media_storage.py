"""Private, account-scoped persistent media storage.

The default backend is a local directory intended to be mounted on durable storage
(e.g. a persistent Docker volume). Files are private by default and never exposed
through a public URL. A remote object-store adapter can be added without changing
callers of this small interface.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
import uuid
from pathlib import Path
from typing import Any

_ACCOUNT_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{1,47}$")
_MEDIA_ID = re.compile(r"^[0-9a-f]{32}$")
_MAX_BYTES = int(os.getenv("DENZA_MEDIA_MAX_BYTES", str(250 * 1024 * 1024)))


class PrivateMediaStore:
    """Filesystem-backed private store with account ownership checks."""

    def __init__(self, root: str | Path | None = None, max_bytes: int | None = None):
        configured = root if root is not None else os.getenv("DENZA_MEDIA_ROOT", "data/private-media")
        self.root = Path(configured).expanduser().resolve()
        self.max_bytes = _MAX_BYTES if max_bytes is None else int(max_bytes)
        if self.max_bytes <= 0:
            raise ValueError("max_bytes must be positive")
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        try:
            self.root.chmod(0o700)
        except OSError:
            pass

    @staticmethod
    def _account(account_id: str) -> str:
        value = str(account_id or "")
        if not _ACCOUNT_ID.fullmatch(value):
            raise ValueError("invalid account id")
        return value

    @staticmethod
    def _media_id(media_id: str) -> str:
        value = str(media_id or "")
        if not _MEDIA_ID.fullmatch(value):
            raise ValueError("invalid media id")
        return value

    def _account_dir(self, account_id: str) -> Path:
        path = self.root / self._account(account_id)
        path.mkdir(parents=True, exist_ok=True, mode=0o700)
        try:
            path.chmod(0o700)
        except OSError:
            pass
        return path

    def put(self, account_id: str, data: bytes, *, filename: str = "media", content_type: str = "application/octet-stream") -> dict[str, Any]:
        account = self._account(account_id)
        if not isinstance(data, (bytes, bytearray, memoryview)):
            raise TypeError("media data must be bytes")
        payload = bytes(data)
        if not payload or len(payload) > self.max_bytes:
            raise ValueError("media must be non-empty and within the configured size limit")
        safe_name = Path(str(filename).replace("\\", "/")).name[:180] or "media"
        safe_type = str(content_type).split(";", 1)[0].strip().lower()[:120] or "application/octet-stream"
        media_id = uuid.uuid4().hex
        directory = self._account_dir(account)
        blob = directory / media_id
        metadata = directory / f"{media_id}.json"
        record = {"id": media_id, "account_id": account, "filename": safe_name,
                  "content_type": safe_type, "size": len(payload),
                  "sha256": hashlib.sha256(payload).hexdigest()}
        fd, temp_name = tempfile.mkstemp(prefix=".upload-", dir=directory)
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            os.chmod(temp_name, 0o600)
            os.replace(temp_name, blob)
            meta_tmp = metadata.with_suffix(".json.tmp")
            meta_tmp.write_text(json.dumps(record, separators=(",", ":")), encoding="utf-8")
            os.chmod(meta_tmp, 0o600)
            os.replace(meta_tmp, metadata)
        finally:
            try:
                os.unlink(temp_name)
            except FileNotFoundError:
                pass
        return dict(record, private=True)

    def get(self, account_id: str, media_id: str) -> tuple[bytes, dict[str, Any]]:
        account = self._account(account_id)
        key = self._media_id(media_id)
        directory = self.root / account
        meta_path, blob_path = directory / f"{key}.json", directory / key
        try:
            metadata = json.loads(meta_path.read_text(encoding="utf-8"))
        except FileNotFoundError as exc:
            raise KeyError("media not found for this account") from exc
        if metadata.get("account_id") != account or metadata.get("id") != key:
            raise PermissionError("media ownership check failed")
        try:
            payload = blob_path.read_bytes()
        except FileNotFoundError as exc:
            raise KeyError("media content is missing") from exc
        if hashlib.sha256(payload).hexdigest() != metadata.get("sha256"):
            raise IOError("media integrity check failed")
        return payload, dict(metadata, private=True)

    def delete(self, account_id: str, media_id: str) -> bool:
        account = self._account(account_id)
        key = self._media_id(media_id)
        directory = self.root / account
        meta_path, blob_path = directory / f"{key}.json", directory / key
        try:
            metadata = json.loads(meta_path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return False
        if metadata.get("account_id") != account or metadata.get("id") != key:
            raise PermissionError("media ownership check failed")
        blob_path.unlink(missing_ok=True)
        meta_path.unlink(missing_ok=True)
        return True
