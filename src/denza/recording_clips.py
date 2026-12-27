"""Clip completed live-stream recordings supplied as authorized local files.

This is an ingestion boundary, not a live-stream recorder: it never connects to
platforms, captures streams, downloads URLs, or bypasses account permissions.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
import hashlib
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterable

from .clip_workflow import ClipDraftBatch, create_clip_drafts, render_approved_candidate
from .clipper import SemanticJudge
from .media_storage import PrivateMediaStore
from .transcription import Transcriber


@dataclass(frozen=True)
class RecordingMetadata:
    recording_id: str
    owner_account_id: str
    status: str
    media_path: str
    authorized: bool


@dataclass(frozen=True)
class StoredRecordingReference:
    """Account-scoped pointer; persist this small record in the app's account database."""
    recording_id: str
    owner_account_id: str
    media_id: str
    sha256: str
    status: str = "completed"
    authorized: bool = True


def _recording_sha256(path: Path) -> str:
    """Hash a recording incrementally so large files are not loaded into memory."""
    digest = hashlib.sha256()
    with path.open("rb") as media_file:
        for chunk in iter(lambda: media_file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _validated_recording_path(
    recording: RecordingMetadata, selected_account_id: str
) -> Path:
    if not isinstance(recording, RecordingMetadata):
        raise ValueError("Recording metadata is required")
    _required_text(recording.recording_id, "recording ID", max_length=128)
    owner_id = _required_text(recording.owner_account_id, "owner account ID", max_length=256)
    status = _required_text(recording.status, "recording status", max_length=32)
    media_path = _required_text(recording.media_path, "local recording path")
    account_id = _required_text(selected_account_id, "selected connected account", max_length=256)
    if recording.authorized is not True:
        raise PermissionError("Explicit recording-owner authorization is required")
    if owner_id != account_id:
        raise PermissionError("Recording belongs to a different account")
    if status != "completed":
        raise ValueError("Only completed recordings can be clipped")
    path = Path(media_path).expanduser()
    if not path.is_file():
        raise FileNotFoundError("Completed local recording was not found")
    return path


def _required_text(value: object, field: str, *, max_length: int = 512) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > max_length:
        raise ValueError(f"Invalid {field}")
    if any(ord(char) < 32 or ord(char) == 127 for char in value):
        raise ValueError(f"Invalid {field}")
    return value.strip()


def persist_completed_recording(
    recording: RecordingMetadata,
    *,
    selected_account_id: str,
    media_store: PrivateMediaStore,
    reference_registry: "RecordingReferenceRegistry",
    content_type: str = "video/mp4",
) -> StoredRecordingReference:
    """Copy an authorized completed recording into the private vault, streaming in chunks."""
    source = _validated_recording_path(recording, selected_account_id)
    stored = media_store.put_file(
        selected_account_id, source, filename=source.name, content_type=content_type
    )
    reference = StoredRecordingReference(
        recording_id=recording.recording_id,
        owner_account_id=recording.owner_account_id,
        media_id=stored["id"],
        sha256=stored["sha256"],
    )
    try:
        reference_registry.put(reference, selected_account_id=selected_account_id)
    except Exception:
        media_store.delete(selected_account_id, stored["id"])
        raise
    return reference



class RecordingReferenceRegistry:
    """SQLite index for durable recording pointers on the same persistent volume."""

    def __init__(self, database_path: str | Path):
        self.database_path = Path(database_path).expanduser().resolve()
        self.database_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        try:
            self.database_path.parent.chmod(0o700)
        except OSError:
            pass
        with self._connection() as connection:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS recording_references (
                    account_id TEXT NOT NULL,
                    recording_id TEXT NOT NULL,
                    media_id TEXT NOT NULL,
                    sha256 TEXT NOT NULL,
                    status TEXT NOT NULL CHECK(status = 'completed'),
                    authorized INTEGER NOT NULL CHECK(authorized = 1),
                    PRIMARY KEY (account_id, recording_id)
                )"""
            )
        try:
            self.database_path.chmod(0o600)
        except OSError:
            pass

    def _connect(self):
        connection = sqlite3.connect(self.database_path, timeout=10)
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA synchronous=FULL")
        return connection

    @contextmanager
    def _connection(self):
        connection = self._connect()
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def put(self, reference: StoredRecordingReference, *, selected_account_id: str) -> None:
        if not isinstance(reference, StoredRecordingReference):
            raise ValueError("Stored recording reference is required")
        account = _required_text(selected_account_id, "selected connected account", max_length=256)
        owner = _required_text(reference.owner_account_id, "owner account ID", max_length=256)
        recording_id = _required_text(reference.recording_id, "recording ID", max_length=128)
        if account != owner:
            raise PermissionError("Stored recording belongs to a different account")
        if reference.authorized is not True or reference.status != "completed":
            raise PermissionError("Only authorized completed recordings can be indexed")
        media_id = _required_text(reference.media_id, "media ID", max_length=64)
        digest = _required_text(reference.sha256, "recording digest", max_length=64)
        if re.fullmatch("[0-9a-f]{32}", media_id) is None:
            raise ValueError("Invalid media ID")
        if re.fullmatch("[0-9a-f]{64}", digest) is None:
            raise ValueError("Invalid recording digest")
        with self._connection() as connection:
            connection.execute(
                """INSERT INTO recording_references
                   (account_id, recording_id, media_id, sha256, status, authorized)
                   VALUES (?, ?, ?, ?, 'completed', 1)""",
                (account, recording_id, media_id, digest),
            )

    def get(self, recording_id: str, *, selected_account_id: str) -> StoredRecordingReference:
        account = _required_text(selected_account_id, "selected connected account", max_length=256)
        key = _required_text(recording_id, "recording ID", max_length=128)
        with self._connection() as connection:
            row = connection.execute(
                """SELECT recording_id, account_id, media_id, sha256, status, authorized
                   FROM recording_references WHERE account_id = ? AND recording_id = ?""",
                (account, key),
            ).fetchone()
        if row is None:
            raise KeyError("recording reference not found for this account")
        return StoredRecordingReference(
            recording_id=row[0], owner_account_id=row[1], media_id=row[2],
            sha256=row[3], status=row[4], authorized=(row[5] == 1),
        )

    def delete(self, recording_id: str, *, selected_account_id: str) -> bool:
        account = _required_text(selected_account_id, "selected connected account", max_length=256)
        key = _required_text(recording_id, "recording ID", max_length=128)
        with self._connection() as connection:
            cursor = connection.execute(
                "DELETE FROM recording_references WHERE account_id = ? AND recording_id = ?",
                (account, key),
            )
            return cursor.rowcount == 1


def restore_stored_recording(
    reference: StoredRecordingReference,
    *,
    selected_account_id: str,
    media_store: PrivateMediaStore,
    destination: str | Path,
) -> RecordingMetadata:
    """Restore a vault recording to a private working path after account and digest checks."""
    if not isinstance(reference, StoredRecordingReference):
        raise ValueError("Stored recording reference is required")
    _required_text(reference.recording_id, "recording ID", max_length=128)
    owner = _required_text(reference.owner_account_id, "owner account ID", max_length=256)
    if reference.authorized is not True:
        raise PermissionError("Stored recording authorization is required")
    if reference.status != "completed":
        raise ValueError("Only completed stored recordings can be restored")
    if owner != _required_text(selected_account_id, "selected connected account", max_length=256):
        raise PermissionError("Stored recording belongs to a different account")
    result = media_store.materialize_to_path(
        selected_account_id, reference.media_id, destination
    )
    if result["sha256"] != reference.sha256:
        Path(destination).unlink(missing_ok=True)
        raise IOError("Stored recording reference digest does not match vault content")
    return RecordingMetadata(
        recording_id=reference.recording_id,
        owner_account_id=owner,
        status="completed",
        media_path=str(Path(destination).expanduser()),
        authorized=True,
    )



def restore_registered_recording(
    recording_id: str,
    *,
    selected_account_id: str,
    media_store: PrivateMediaStore,
    reference_registry: RecordingReferenceRegistry,
    destination: str | Path,
) -> RecordingMetadata:
    """Look up a durable account-scoped reference and restore its verified media."""
    reference = reference_registry.get(
        recording_id, selected_account_id=selected_account_id
    )
    return restore_stored_recording(
        reference,
        selected_account_id=selected_account_id,
        media_store=media_store,
        destination=destination,
    )


def create_recording_clip_drafts(
    recording: RecordingMetadata,
    *,
    selected_account_id: str,
    transcriber: Transcriber | None,
    provider_name: str,
    language: str = "und",
    media_duration: float | None = None,
    target_terms: Iterable[str] = (),
    semantic_judge: SemanticJudge | None = None,
    min_duration: float = 15.0,
    max_duration: float = 60.0,
    limit: int = 10,
    cut_style: str | None = None,
) -> ClipDraftBatch:
    """Create approval-only clip drafts from a completed, authorized recording."""
    path = _validated_recording_path(recording, selected_account_id)
    batch = create_clip_drafts(
        path, authorized=True, transcriber=transcriber, provider_name=provider_name,
        language=language, media_duration=media_duration, target_terms=target_terms,
        semantic_judge=semantic_judge, min_duration=min_duration,
        max_duration=max_duration, limit=limit, cut_style=cut_style,
    )
    return replace(batch, source_sha256=_recording_sha256(path))


def render_recording_clip_draft(
    recording: RecordingMetadata,
    batch: ClipDraftBatch,
    candidate_index: int,
    output_path: str | Path,
    *,
    selected_account_id: str,
    approved: bool,
    width: int = 1080,
    height: int = 1920,
) -> dict:
    """Render one candidate from its originating recording after explicit approval."""
    path = _validated_recording_path(recording, selected_account_id)
    if approved is not True:
        raise PermissionError("Clip must be explicitly approved before rendering")
    if not isinstance(batch, ClipDraftBatch) or batch.status != "approval_required":
        raise ValueError("An approval-required recording clip batch is required")
    if batch.source_name != path.name:
        raise ValueError("Clip draft batch does not belong to the selected recording file")
    if not batch.source_sha256 or batch.source_sha256 != _recording_sha256(path):
        raise ValueError("Recording content does not match the clip draft batch source")
    return render_approved_candidate(
        path, batch, candidate_index, output_path, approved=True,
        width=width, height=height,
    )
