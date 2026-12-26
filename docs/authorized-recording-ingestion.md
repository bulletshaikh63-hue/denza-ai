# Authorized recording ingestion

`denza.recording_clips.create_recording_clip_drafts` accepts a completed local recording only when:
- Metadata is a `RecordingMetadata` instance.
- Recording ID, owner account ID, status, media path, and selected account are bounded non-empty strings without control characters.
- The selected account exactly matches the recording owner.
- `authorized` is the literal boolean `True`.
- Status is exactly `completed` and the local media file exists.

The function delegates to the existing transcript/clip workflow and returns approval-required drafts. It does not record live streams, fetch remote URLs, access private feeds, or publish. Live capture, provider webhooks, durable recording storage, and production account-auth integration are separate deployment/integration work and are not claimed as implemented.
