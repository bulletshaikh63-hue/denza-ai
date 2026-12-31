# Denza cloud video worker

## Run

Open the dashboard's **Clips Library** tab. Select a local MP4/MOV/MKV/WebM
file up to 500 MB, or paste an HTTPS GitHub Release asset URL. Direct upload
creates a public prerelease in the connected public repository, uploads the
source asset, and dispatches the worker. Files uploaded to a public repository
release are publicly accessible. The dashboard requires an explicit acknowledgement of that public visibility before starting a direct upload or processing an existing release URL; use only source material you are authorized to share publicly. For a manual Actions dispatch, first create the job record through the dashboard; then supply that same job ID and release asset URL to **Denza Long Video Worker**. The downloader
checks the release URL and redirect host and enforces the same 500 MB limit.

The worker installs FFmpeg and faster-whisper, transcribes locally on the
GitHub Actions runner, selects up to five transcript-centered excerpts, creates
SRT captions, and exports vertical 1080×1920 MP4 clips. After the validated source download, the persistent queue moves to `processing` before transcription and clip generation, so the dashboard distinguishes download/setup from the compute-heavy stage.

## Carousel Studio

The dashboard's Carousel Studio accepts a topic, an HTTPS source URL and a required verified source summary (up to 1,800 characters). Without source context the worker deliberately skips LLM generation and emits a generic six-slide fallback, preventing unsupported claims. The worker also exports a six-page PDF and includes it in the review ZIP alongside the six PNGs and manifest; the dashboard exposes direct PDF and individual PNG downloads. This implementation currently lives on the unmerged PR #52 feature branch; GitHub's manual workflow dispatch becomes available on the deployed default branch only after the workflow is merged there. The local CLI can be used from the feature branch meanwhile. The cloud worker verifies that the dispatched URL and topic match the persistent job record, then generates six original 1080×1350 PNG slides, a JSON manifest and a ZIP artifact. Model output is constrained to the supplied source context; when no model is configured or its response is incomplete, a cautious six-slide fallback is used. The artifact is retained for 14 days.

Each slide has its own Approve/Reject action. Decisions are saved under `data/carousel-reviews/<job-id>/<slide-id>.json` as review metadata only. The workflow does not publish or schedule carousel content automatically. A source URL must be HTTPS and must be accessible to the GitHub Actions runner.

## Review handoff

The run uploads `denza-clips-N` as a GitHub Actions artifact for 14 days.
It contains each MP4, SRT sidecar and `manifest.json`. Every clip remains
`awaiting_human_review`; the manifest has `approval_required=true` and
`published=false`. Nothing is auto-published.

Telegram notifications are text-only operational alerts. Video files stay in
Denza's Clips Library/review artifact flow and are never sent through Telegram.

## Remaining integration

The dashboard can upload a selected source video to a public GitHub Release,
trigger the worker, and list recent worker runs. Clips Library lists each run's artifact size and expiry and provides an authenticated
**Download ZIP** action. The ZIP contains MP4 clips, SRT caption sidecars and
manifest.json. Inline MP4 preview and per-clip SRT downloads are available in supported browsers; Download ZIP remains the fallback. Artifact links expire with GitHub's configured retention. The dashboard also keeps a recent persistent queue-history view for jobs outside the latest eight workflow runs, including completed/failed status, the recorded workflow link, and an authenticated artifact ZIP action when the saved run still has a retained artifact. Completed live-capture jobs with an unexpired source/checkpoint artifact also expose **Resume captured segments**, which creates a new queue record and dispatches the live worker with the original run ID; it restores and reprocesses saved segments without capturing the stream again. The resume run ID is stored on the new job record and validated against the workflow input before the prior artifact is restored. A compact status summary counts queued, running, capturing, processing, completed and failed jobs across the recent queue snapshot. Queue filenames are ordered by their embedded creation timestamp before selecting the newest 12, so long-video and live-capture jobs are not grouped by their different ID prefixes. Smart face-aware reframing, synchronized silence removal, persistent cloud queue and live-stream capture are implemented on the feature branch; automatic artifact-to-dashboard indexing remains future work. GitHub Actions runtime, storage and artifact retention
limits apply.


## Inline clip review

After a successful worker run, the Clips Library downloads the authenticated Actions artifact in-browser, reads its ZIP directory (stored/deflate entries), loads `manifest.json`, and previews each MP4 in an individual player. SRT sidecars can be downloaded from each card. Approve/Reject writes a separate JSON decision under `data/clip-reviews/` on the configured branch. These decisions are review metadata only: they do not publish clips or alter the worker manifest. The browser needs support for the `DecompressionStream('deflate-raw')` API; if unavailable, use Download ZIP and review locally.


## Smart face reframing

Vertical export samples frames across each selected clip with OpenCV's bundled Haar face detector, follows the largest detected face with a time-interpolated FFmpeg crop, and keeps the subject near the center of the 9:16 frame. If OpenCV is unavailable, no face is detected, or the source is already too narrow for a horizontal crop, export falls back to the existing center-crop pipeline. This is lightweight face detection, not identity recognition or multi-person tracking.


## Quiet-edge trimming

Before captioning/export, each selected clip trims quiet leading/trailing margins using the transcription/VAD segment boundaries, retaining a short 250 ms speech lead/tail. Very short results are left unchanged. This keeps subtitle timestamps aligned. Internal pauses are also detected with FFmpeg silencedetect; video and audio are trimmed to the same retained intervals, concatenated, and SRT timestamps are remapped to the shortened timeline. If no audio stream is available, the worker safely falls back to the uncut clip.


## Internal silence removal

The worker detects pauses of at least 650 ms below -35 dB, builds the non-silent interval list, and applies matching video trim/setpts and audio atrim/asetpts chains before concatenation. Captions are split across retained speech intervals and retimed to the concatenated timeline. Short kept fragments are discarded; if detection fails or the source has no audio, the original clip timing is preserved. These defaults are conservative and can be tuned in the Python worker.


## Persistent job queue

Each dashboard submission first commits a job record under data/video-jobs/<job-id>.json with status queued, then dispatches a uniquely named GitHub Actions run. GitHub Actions queues runs when runner capacity is busy; no custom concurrency group replaces or cancels pending jobs. The worker marks each record running, capturing, processing, completed or failed using the workflow GITHUB_TOKEN with contents:write permission. It stores the GitHub Actions run ID in the persistent record as soon as the runner starts, so queue history can link to the exact execution even before completion. Before downloading or capturing, each worker also verifies that its dispatched source URL exactly matches the source saved in that job record; a mismatched manual dispatch is rejected. The validator also requires the long-video versus authorized-live source field to match the job's source type. Status updates re-read the latest record and retry bounded GitHub SHA conflicts, preventing simultaneous progress updates from silently overwriting each other. The queue enforces lifecycle transitions: completed records cannot be reopened, failed records may be explicitly retried by dispatching the worker again, and queued jobs cannot jump directly to completed. The Clips Library shows queued records before the workflow run appears and reads the persistent status alongside recent runs. For active runs it also reads the Actions jobs endpoint and displays the current/next workflow step plus completed-step progress; queued runs are labelled as waiting for a runner. If dispatch fails after the record commit, the record remains visibly queued for diagnosis/retry. Failed workflow runs expose a **Retry failed job** action only when the matching persistent record is still marked failed. A queued record older than five minutes with no matching workflow run exposes **Dispatch queued job**, allowing recovery when the initial workflow dispatch did not create a run; recent queued records are deliberately left alone to avoid duplicate dispatch during GitHub's run-list propagation delay. The duplicate-dispatch guard checks the full latest 100-run window for both worker workflows, while the dashboard displays only the eight newest runs. The dashboard reloads and validates that record, reuses its saved source/options, and dispatches the matching worker; it does not upload the source again or bypass clip-level human review. Retry remains subject to the same source URL validation, live-host allowlist, workflow limits and repository permissions.


## Authorized live HLS capture

The separate **Denza Authorized Live Stream Capture** workflow accepts a publicly reachable HTTPS HLS media-playlist URL, captures 30–900 seconds into rolling 60-second MP4 segments, then transcribes each segment using a cached Whisper model. The worker ranks candidates across the segments, keeps the top requested clips, and writes one root manifest for the Clips Library preview. The dashboard creates the persistent queue record and dispatches this workflow; live jobs appear with ordinary video jobs in Clips Library.

Before use, add a repository Actions variable named `DENZA_LIVE_ALLOWED_HOSTS` containing the exact permitted hostname(s), comma-separated (for example, `media.example`). No host is trusted by default. The initial playlist must be HTTPS on the exact allow-listed hostname, use the standard HTTPS port, contain a valid URL authority, must not redirect, and must be a media playlist rather than a master playlist. Segment and key references must stay on the same allow-listed host and standard HTTPS port, without embedded credentials. FFmpeg writes one-minute MP4 chunks; clip selection ranks candidates across all chunks and caps the final review set at five. FFmpeg is restricted to network protocols and capture time is capped at 15 minutes. DRM-protected streams, authentication/cookie workflows, master playlists, private/unlisted hostnames and arbitrary network destinations are intentionally unsupported. Only capture streams you own or are authorized to record.

Live capture retains the captured source MP4 and generated review clips in a 14-day GitHub Actions artifact. The source may contain third-party material; keep repository visibility and artifact access in mind. The workflow does not publish or distribute captured content.


### Interrupted stream recovery

If the live source disconnects or FFmpeg exits non-zero after writing one or more valid MP4 segments, Denza preserves and processes those completed segments rather than discarding the whole capture. A failure before any usable segment is produced still marks the job failed.


### Job progress states and retries

The persistent queue exposes `queued`, `running`, `capturing`, `processing`, `completed` and `failed`. The dashboard shows queued records before a workflow run appears, then the current capture or processing state. FFmpeg capture retries up to two times with bounded exponential backoff when a transient failure occurs before any usable segment is written. If the source disconnects after producing valid segments, those segments are retained and processed rather than discarded.


### Incremental live processing

The live worker now runs capture and segment processing together. FFmpeg writes rolling MP4 chunks; once a newer chunk appears, the previous closed chunk is handed immediately to transcription and clip extraction while capture continues. Only the newest file is held back until it is closed. Segment work runs sequentially in the bounded capture process (no unbounded task queue); FFmpeg also has a hard runtime deadline of capture duration plus 120 seconds. The final step ranks all segment candidates into one human-review manifest. The persistent job changes from `capturing` to `processing` when the first finalized segment is ready. If a segment-processing callback fails unexpectedly, the FFmpeg child is terminated and reaped.


### Segment checkpoints and recovery

Each finalized live segment is identified by its filename and SHA-256 content hash. The worker atomically writes a checkpoint to `output/clips/live-processing-checkpoint.json` after a segment succeeds. A segment is skipped on re-entry only when its source hash still matches and every referenced MP4/SRT output still exists inside the output directory; changed or incomplete outputs are processed again. Checkpoint writes use a same-directory temporary file, flush/fsync and atomic replace so an interrupted write does not leave a half-written JSON document. Failed segment processing is retried up to two additional times with bounded backoff, and the last failure is retained in the checkpoint.

The checkpoint and source segments are included in the normal 14-day review artifact. To resume processing in a new workflow run, supply the prior successful run ID in the optional `resume_run_id` input. The workflow downloads the prior `denza-live-clips-*` artifact with the read-only Actions permission, restores its original directory layout, and runs `resume-live-processing` without recapturing the source. The resume command rechecks each source hash and output file, skips verified segments, and retries incomplete/failed segments. Leave `resume_run_id` blank for a fresh capture. Resume only recovers captured segments in that artifact; it cannot recreate a lost live broadcast interval. Artifacts expire after 14 days.
