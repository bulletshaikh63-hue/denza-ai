# Authorized recording ingestion

`denza.recording_clips.create_recording_clip_drafts` accepts a completed local recording only when:
- Metadata is a `RecordingMetadata` instance.
- Recording ID, owner account ID, status, media path, and selected account are bounded non-empty strings without control characters.
- The selected account exactly matches the recording owner.
- `authorized` is the literal boolean `True`.
- Status is exactly `completed` and the local media file exists.

The returned `ClipDraftBatch` remains in `approval_required` state. To render a selected candidate, call `render_recording_clip_draft` with the same recording metadata, selected account, batch, candidate index, output path, and `approved=True`. The render boundary revalidates local-file existence, owner/account equality, completion status, and literal approval. It requires both the source filename and a SHA-256 digest of the recording contents to match the batch. The digest is calculated in 1 MiB chunks (without loading the whole video into memory) when drafts are created and rechecked before rendering, so replacing a file while keeping the same filename is rejected. Rendered output remains a local draft and is not published.

## Private media vault integration

`PrivateMediaStore.put_file` streams a completed local media file into the account-scoped vault in 1 MiB chunks, enforcing the configured maximum size while calculating SHA-256. It does not load the full video into memory. `materialize_to_path` restores a private blob to a local working path incrementally, verifies the stored size and digest before atomic placement, and removes incomplete temporary output on failure.

The recording workflow exposes two explicit integration helpers:
- `persist_completed_recording` revalidates completion, account ownership, local-file existence, and literal authorization before storing the source. It returns a `StoredRecordingReference` containing the account ID, recording ID, vault media ID, and digest.
- `restore_stored_recording` requires the same selected account and an authorized completed reference, then materializes and verifies the source before returning `RecordingMetadata` suitable for the existing clip-draft pipeline.

The `StoredRecordingReference` is a small pointer that the application must persist in its authenticated, account-scoped database. The helper does not create that database record or authenticate a user session; callers must derive `selected_account_id` from a verified server-side session, never from an untrusted client-supplied account field. The local vault must be mounted on durable storage. Ephemeral CI storage is not production persistence.

This module does not record live streams, fetch remote URLs, access private feeds, or publish. Live capture, provider webhooks, production session authentication, durable database wiring, backup/restore verification, and a production object-store adapter remain separate work and are not claimed as implemented.

The SHA-256 digest is an integrity check for file contents, not a signature or proof of ownership. Explicit authorization and account ownership remain separate requirements.
