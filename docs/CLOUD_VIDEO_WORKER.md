# Denza cloud long-video worker

## Current workflow

The **Denza Long Video Worker** is a manual GitHub Actions workflow on the
default branch. Upload a video you own or are authorized to process to a
GitHub Release in this repository, then open **Actions → Denza Long Video
Worker → Run workflow** and provide:

- A new unique job ID (letters, numbers, hyphens or underscores).
- The exact HTTPS GitHub Release asset URL.
- Optional transcription language.
- A maximum of one to five review clips.

The worker creates a persistent queued record under
`data/video-jobs/<job-id>.json`, changes its state through running and
processing, validates that the supplied source exactly matches the record,
and downloads only supported GitHub Release video assets (MP4, MOV, MKV or
WebM) up to 500 MB. Redirects are disabled by default and at most one
redirect to a validated GitHub asset host is followed.

GitHub Release assets in a public repository are publicly accessible. Use
only source material you are authorized to upload and make public. Do not put
private tokens or signed URLs in the source URL.

## Processing and review

The worker installs FFmpeg and faster-whisper on a GitHub Actions runner,
transcribes the video, ranks non-overlapping transcript-centered excerpts,
trims quiet clip edges and internal pauses where safe, creates SRT captions,
and exports vertical MP4 clips. Optional face-aware reframing uses OpenCV;
if it is unavailable or no suitable face is detected, the renderer falls
back to center crop.

The worker uploads MP4 clips, SRT sidecars and `manifest.json` as a GitHub
Actions artifact named `denza-clips-N` with 14-day retention. Every clip is
marked `awaiting_human_review`; the manifest sets
`approval_required=true` and `published=false`. This workflow never
publishes or sends media to social platforms.

Job records enforce lifecycle transitions. Completed jobs cannot be reopened;
failed jobs may be explicitly retried with a new run after checking the
record. Source validation rejects mismatched URLs and invalid job IDs.
Workflow failures attempt to mark the persistent record failed.

## Local CLI

With dependencies installed and `PYTHONPATH=src`:

```bash
python -m denza.cli process-video --input source.mp4 --output output/clips --max-clips 5
```

To create a queue record independently, set `GITHUB_REPOSITORY` and
`GITHUB_TOKEN`, then run:

```bash
python -m denza.cli create-video-job --job-id unique-job-id --source-url "https://github.com/OWNER/REPO/releases/download/TAG/video.mp4"
```

## Current limitations

- The dashboard's Clips Library upload/dispatch and artifact-preview UI is
  not yet integrated on `main`; run the worker from GitHub Actions and
  download its artifact from the workflow run.
- The worker does not publish, schedule or approve clips automatically.
- It accepts GitHub Release assets only; arbitrary external URLs are rejected.
- Artifact access and expiry follow GitHub repository visibility and Actions
  retention settings.
