"""Private, account-scoped persistent media storage.

The default backend is a local directory intended to be mounted on durable storage
(e.g. a persistent Docker volume). Files are private by default and never exposed
through a public URL. Writes use same-directory atomic replacement and fsync so a
successful put survives process restarts and requests filesystem durability.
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


def _parse_max_bytes(value: str) -> int:
    """Parse a positive decimal byte limit without accepting coercive values."""
    if not isinstance(value, str) or re.fullmatch(r"[1-9][0-9]*", value) is None:
        raise ValueError("DENZA_MEDIA_MAX_BYTES must be a positive decimal integer")
    return int(value)


_MAX_BYTES = _parse_max_bytes(os.getenv("DENZA_MEDIA_MAX_BYTES", str(250 * 1024 * 1024)))


def _fsync_directory(directory: Path) -> None:
    """Persist directory-entry changes where the platform supports directory fsync."""
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
    descriptor = None
    try:
        descriptor = os.open(str(directory), flags)
        os.fsync(descriptor)
    except OSError:
        # Some platforms/filesystems do not permit opening or syncing directories.
        # File contents are still fsynced before atomic replacement.
        return
    finally:
        if descriptor is not None:
            os.close(descriptor)


class PrivateMediaStore:
    """Filesystem-backed private store with account ownership checks."""

    def __init__(self, root: str | Path | None = None, max_bytes: int | None = None):
        configured = root if root is not None else os.getenv("DENZA_MEDIA_ROOT", "data/private-media")
        self.root = Path(configured).expanduser().resolve()
        if max_bytes is None:
            self.max_bytes = _MAX_BYTES
        elif isinstance(max_bytes, bool) or not isinstance(max_bytes, int) or max_bytes <= 0:
            raise ValueError("max_bytes must be a positive integer")
        else:
            self.max_bytes = max_bytes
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
        blob_temp = None
        metadata_temp = None
        try:
            fd, blob_temp = tempfile.mkstemp(prefix=".upload-", dir=directory)
            with os.fdopen(fd, "wb") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            os.chmod(blob_temp, 0o600)
            os.replace(blob_temp, blob)
            blob_temp = None
            _fsync_directory(directory)

            meta_fd, metadata_temp = tempfile.mkstemp(prefix=".metadata-", suffix=".tmp", dir=directory)
            with os.fdopen(meta_fd, "w", encoding="utf-8") as handle:
                json.dump(record, handle, separators=(",", ":"))
                handle.flush()
                os.fsync(handle.fileno())
            os.chmod(metadata_temp, 0o600)
            os.replace(metadata_temp, metadata)
            metadata_temp = None
            _fsync_directory(directory)
        except Exception:
            blob.unlink(missing_ok=True)
            metadata.unlink(missing_ok=True)
            raise
        finally:
            for temporary in (blob_temp, metadata_temp):
                if temporary:
                    try:
                        os.unlink(temporary)
                    except FileNotFoundError:
                        pass
        return dict(record, private=True)

    def put_file(self, account_id: str, source_path: str | Path, *, filename: str | None = None, content_type: str = "application/octet-stream") -> dict[str, Any]:
        """Persist a local file incrementally without reading the entire media into RAM."""
        account = self._account(account_id)
        source = Path(source_path).expanduser()
        if not source.is_file():
            raise FileNotFoundError("media source file was not found")
        safe_name = Path(str(filename if filename is not None else source.name).replace("\\", "/")).name[:180] or "media"
        safe_type = str(content_type).split(";", 1)[0].strip().lower()[:120] or "application/octet-stream"
        media_id = uuid.uuid4().hex
        directory = self._account_dir(account)
        blob = directory / media_id
        metadata = directory / f"{media_id}.json"
        blob_temp = metadata_temp = None
        digest = hashlib.sha256()
        size = 0
        try:
            fd, blob_temp = tempfile.mkstemp(prefix=".upload-", dir=directory)
            # Wrap the descriptor before opening the source. If source.open()
            # fails, the temporary descriptor is still closed deterministically.
            with os.fdopen(fd, "wb") as outgoing:
                with source.open("rb") as incoming:
                    while True:
                        chunk = incoming.read(1024 * 1024)
                        if not chunk:
                            break
                        size += len(chunk)
                        if size > self.max_bytes:
                            raise ValueError("media exceeds the configured size limit")
                        digest.update(chunk)
                        outgoing.write(chunk)
                if size == 0:
                    raise ValueError("media must be non-empty")
                outgoing.flush()
                os.fsync(outgoing.fileno())
            os.chmod(blob_temp, 0o600)
            os.replace(blob_temp, blob)
            blob_temp = None
            _fsync_directory(directory)
            record = {"id": media_id, "account_id": account, "filename": safe_name,
                      "content_type": safe_type, "size": size, "sha256": digest.hexdigest()}
            meta_fd, metadata_temp = tempfile.mkstemp(prefix=".metadata-", suffix=".tmp", dir=directory)
            with os.fdopen(meta_fd, "w", encoding="utf-8") as handle:
                json.dump(record, handle, separators=(",", ":"))
                handle.flush()
                os.fsync(handle.fileno())
            os.chmod(metadata_temp, 0o600)
            os.replace(metadata_temp, metadata)
            metadata_temp = None
            _fsync_directory(directory)
        except Exception:
            blob.unlink(missing_ok=True)
            metadata.unlink(missing_ok=True)
            raise
        finally:
            for temporary in (blob_temp, metadata_temp):
                if temporary:
                    try:
                        os.unlink(temporary)
                    except FileNotFoundError:
                        pass
        return dict(record, private=True)

    def materialize_to_path(self, account_id: str, media_id: str, destination: str | Path) -> dict[str, Any]:
        """Copy a private blob to a local working path while streaming and verifying it."""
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
        expected_size = metadata.get("size")
        expected_digest = metadata.get("sha256")
        if (isinstance(expected_size, bool) or not isinstance(expected_size, int)
                or expected_size <= 0 or not isinstance(expected_digest, str)
                or re.fullmatch(r"[0-9a-f]{64}", expected_digest) is None):
            raise IOError("media metadata is invalid")
        target = Path(destination).expanduser()
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = None
        digest = hashlib.sha256()
        size = 0
        try:
            fd, temporary = tempfile.mkstemp(prefix=".materialize-", dir=target.parent)
            # Close the destination descriptor even when the vault blob cannot
            # be opened (for example, after an out-of-band deletion).
            with os.fdopen(fd, "wb") as outgoing:
                with blob_path.open("rb") as incoming:
                    while True:
                        chunk = incoming.read(1024 * 1024)
                        if not chunk:
                            break
                        size += len(chunk)
                        digest.update(chunk)
                        outgoing.write(chunk)
                outgoing.flush()
                os.fsync(outgoing.fileno())
            if size != expected_size or digest.hexdigest() != expected_digest:
                raise IOError("media integrity check failed")
            os.chmod(temporary, 0o600)
            os.replace(temporary, target)
            temporary = None
            _fsync_directory(target.parent)
        finally:
            if temporary:
                try:
                    os.unlink(temporary)
                except FileNotFoundError:
                    pass
        return dict(metadata, private=True, materialized_path=str(target))

    def open_verified(self, account_id: str, media_id: str):
        """Return an integrity-verified immutable snapshot of a private blob.

        The snapshot is memory-bounded (1 MiB spool threshold) and must be
        closed by the caller, including when a downstream client disconnects.
        """
        account = self._account(account_id)
        key = self._media_id(media_id)
        directory = self.root / account
        meta_path, blob_path = directory / f"{key}.json", directory / key
        try:
            metadata = json.loads(meta_path.read_text(encoding="utf-8"))
        except FileNotFoundError as exc:
            raise KeyError("media not found for this account") from exc
        if not isinstance(metadata, dict):
            raise IOError("media metadata is invalid")
        if metadata.get("account_id") != account or metadata.get("id") != key:
            raise PermissionError("media ownership check failed")
        expected_size = metadata.get("size")
        expected_digest = metadata.get("sha256")
        content_type = metadata.get("content_type")
        mime_pattern = r"[a-z0-9!#$&^_.+-]+/[a-z0-9!#$&^_.+-]+"
        if (isinstance(expected_size, bool) or not isinstance(expected_size, int)
                or expected_size <= 0
                or not isinstance(expected_digest, str)
                or re.fullmatch(r"[0-9a-f]{64}", expected_digest) is None
                or not isinstance(content_type, str)
                or re.fullmatch(mime_pattern, content_type) is None):
            raise IOError("media metadata is invalid")

        # Hash and copy before returning. Serving the original inode after
        # verification would leave a time-of-check/time-of-use mutation window.
        verified = tempfile.SpooledTemporaryFile(max_size=1024 * 1024, mode="w+b")
        digest = hashlib.sha256()
        size = 0
        try:
            with blob_path.open("rb") as source:
                while True:
                    chunk = source.read(1024 * 1024)
                    if not chunk:
                        break
                    size += len(chunk)
                    digest.update(chunk)
                    verified.write(chunk)
            if size != expected_size or digest.hexdigest() != expected_digest:
                raise IOError("media integrity check failed")
            verified.seek(0)
            return verified, dict(metadata, private=True)
        except Exception:
            verified.close()
            raise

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
        _fsync_directory(directory)
        return True
