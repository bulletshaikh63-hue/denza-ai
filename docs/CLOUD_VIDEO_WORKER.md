# Denza cloud video worker

## Run

Open GitHub Actions → **Denza Long Video Worker** → Run workflow. Provide an
HTTPS GitHub Release asset URL ending in MP4, MOV, MKV or WebM. The downloader
accepts only GitHub release URLs, checks the redirect host, streams the file,
and enforces a 500 MB limit.

The worker installs FFmpeg and faster-whisper, transcribes locally on the
GitHub Actions runner, selects up to five transcript-centered excerpts, creates
SRT captions, and exports vertical 1080×1920 MP4 clips.

## Review handoff

The run uploads `denza-clips-N` as a GitHub Actions artifact for 14 days.
It contains each MP4, SRT sidecar and `manifest.json`. Every clip remains
`awaiting_human_review`; the manifest has `approval_required=true` and
`published=false`. Nothing is auto-published.

Telegram notifications are text-only operational alerts. Video files stay in
Denza's Clips Library/review artifact flow and are never sent through Telegram.

## Remaining integration

The dashboard's direct upload control and artifact browser are not yet wired.
Users currently start the workflow from GitHub Actions and download the
artifact from that run. Smart face tracking, silence removal, live-stream
capture, persistent cloud queue and automatic artifact-to-dashboard indexing
remain future work. GitHub Actions runtime, storage and artifact retention
limits apply.
