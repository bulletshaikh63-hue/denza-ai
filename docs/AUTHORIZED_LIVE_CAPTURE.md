# Authorized live-stream capture

The **Denza Authorized Live Stream Capture** workflow is an opt-in, manual
GitHub Actions workflow for HLS streams that the operator owns or is
explicitly authorized to record. It does not publish captured media.

## Required allowlist

Before dispatch, add a repository Actions variable named
`DENZA_LIVE_ALLOWED_HOSTS` containing exact hostnames, comma-separated.
There is no default trusted host. Use only hostnames under your control or
hosts for which recording permission has been granted.

The worker requires:
- HTTPS on the standard port 443.
- A host explicitly present in the allowlist.
- A hostname that resolves only to public IP addresses at validation time.
- A media playlist (not an HLS master playlist).
- No redirects, embedded credentials, query-string tokens or fragments.
- Segment and key references on the same HTTPS host and standard port.

Private/local IPs, localhost, custom ports, unlisted hosts, DRM, authentication
cookies and arbitrary external network destinations are unsupported. The
capture duration is bounded to 30–900 seconds; segments are 30–180 seconds.
Only capture content you are authorized to record.

## Workflow

Open **Actions → Denza Authorized Live Stream Capture → Run workflow**.
Provide a unique job ID, the allowlisted HLS media-playlist URL, capture
duration, transcription language and maximum review clips. The worker creates
a persistent record under `data/video-jobs/`, validates the exact dispatched
URL against that record, captures rolling MP4 segments and processes closed
segments while capture continues.

A checkpoint records each segment's SHA-256 hash and output references using
atomic writes. On a later run, set `resume_run_id` to a prior successful
workflow run ID. The workflow restores that run's retained artifact and
reprocesses only missing, changed or incomplete segment outputs. Artifacts
expire after 14 days; a resume cannot recover broadcast time that was never
captured.

## Review and limitations

The worker produces MP4 clips, SRT captions and a root `manifest.json`.
Every clip remains `awaiting_human_review`; the manifest sets
`approval_required=true` and `published=false`. No social publishing,
scheduling or Telegram media delivery occurs.

The dashboard's live-stream form, persistent queue view and inline artifact
review are not yet integrated on `main`. Use the GitHub Actions workflow and
download the artifact from its run. The source and resulting artifact may
contain third-party material; repository visibility and artifact access follow
GitHub settings.
