# Authorized recording ingestion

`denza.recording_clips.create_recording_clip_drafts` accepts a completed local recording only when:
- Metadata is a `RecordingMetadata` instance.
- Recording ID, owner account ID, status, media path, and selected account are bounded non-empty strings without control characters.
- The selected account exactly matches the recording owner.
- `authorized` is the literal boolean `True`.
- Status is exactly `completed` and the local media file exists.

The returned `ClipDraftBatch` remains in `approval_required` state. To render a selected candidate, call `render_recording_clip_draft` with the same recording metadata, selected account, batch, candidate index, output path, and `approved=True`. The render boundary revalidates local-file existence, owner/account equality, completion status, and literal approval. It requires both the source filename and a SHA-256 digest of the recording contents to match the batch. The digest is calculated in 1 MiB chunks (without loading the whole video into memory) when drafts are created and rechecked before rendering, so replacing a file while keeping the same filename is rejected. Rendered output remains a local draft and is not published.

This module does not record live streams, fetch remote URLs, access private feeds, or publish. Live capture, provider webhooks, durable recording storage, and production account-auth integration are separate deployment/integration work and are not claimed as implemented.

The SHA-256 digest is an integrity check for the local file contents, not a signature, proof of ownership, or durable remote recording identity. Account ownership and explicit authorization checks remain separate requirements.

## Private media persistence boundary

`denza.media_storage.PrivateMediaStore` is a separate filesystem-backed, account-scoped vault. Successful writes fsync the blob and metadata files, atomically replace temporary files within the account directory, and fsync directory entries where the host filesystem supports it. Reads verify the stored SHA-256 digest; deletes sync the directory after removing both entries. A new store instance can reopen data on the same persistent volume.

This improves crash consistency on supported local filesystems; it does not turn ephemeral GitHub Actions storage into durable storage. Production still needs a persistent mounted volume or a separately implemented object-store adapter, backup/restore verification, real authenticated user sessions, and account-isolation tests in the deployed environment. The recording clip workflow is not yet automatically wired to upload or retrieve recordings through this vault.
