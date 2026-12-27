# Authorized batch media ingestion

`denza.batch_upload.upload_owned_media_batch` stores 1–20 user-supplied local media files in the private account-scoped vault.

- Requires literal `authorized=True` and a validated selected account ID.
- Each file is streamed through `PrivateMediaStore.put_file`, retaining the configured byte limit and SHA-256 integrity metadata.
- Each file receives an independent success/error result; one invalid or missing file does not stop the remaining batch.
- Results are labeled complete, partial or failed.
- No file is published, sent to a social platform, or exposed through a public URL.

This is a storage API primitive, not a mobile upload screen. The host must derive the account ID from a verified server-side session and enforce its own request-body and total-batch size limits.
