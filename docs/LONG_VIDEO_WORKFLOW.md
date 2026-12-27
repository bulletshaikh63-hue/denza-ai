# Long video → Shorts workflow

The upload-first processor is available as `denza.long_video.create_long_video_clips`.
It transcribes a user-supplied local video, ranks transcript-centered excerpts,
creates SRT captions, exports vertical MP4 files and writes a review manifest.

## Worker requirements

- FFmpeg and ffprobe must be installed on the worker.
- Install the optional transcription engine in the worker image: `pip install faster-whisper`.
- The default transcription model is `small`, CPU/int8. First use downloads model weights;
  provision sufficient disk, memory and execution time in the worker environment.
- No source video is uploaded by this module to a third party. Transcription runs locally
  in the worker. A custom transcriber callable can be injected for another approved engine.

## Python usage

```python
from denza.long_video import create_long_video_clips

manifest = create_long_video_clips(
    "uploads/interview.mp4",
    "output/shorts/interview",
    max_clips=5,
    min_clip_seconds=20,
    max_clip_seconds=60,
    language="en",
)
```

Each output folder contains `clip_NN.mp4`, matching `clip_NN.srt` sidecars,
and `manifest.json`. Clips are marked `awaiting_human_review`; the manifest
sets `approval_required=true` and `published=false`. This module remains the
local processing engine. Dashboard upload, cloud worker orchestration, Clips
Library review handoff, and authorized live HLS capture are documented in
`CLOUD_VIDEO_WORKER.md`. These integrations do not bypass human approval.

## Limits

- Automatic highlight ranking is transcript-heuristic based; it does not claim semantic
  understanding or engagement prediction.
- Vertical framing uses center crop. Per-face smart reframing and silence removal are
  future milestones.
- Large video processing should run in a worker with adequate CPU, storage and timeout.


### Playlist response limits

HLS media playlists are fetched with redirects disabled, bounded network timeouts, and streaming reads capped at 2 MiB. Both oversized Content-Length responses and chunked bodies that exceed the cap are rejected before FFmpeg starts.
