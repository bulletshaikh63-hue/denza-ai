# Katran parity checkpoint — 27 December 2026 (refreshed after live-worker recovery work)

## Evidence rules

This is a capability comparison, not a claim that Katran's marketing descriptions are independently verified. Katran's own pages distinguish the private creator pilot from Katran Business. The official creator page says access is opening in batches; its documentation says the product is not open to everyone yet. Katran Business publishes a separate feature-status table. Treat items marked 'Works today' there as vendor-reported status, not independent testing.

Official references:
- https://solodac.com/katran
- https://katran.solodac.com/docs
- https://katran.solodac.com/?src=ig-dm

## Official-site refresh — 27 December 2026

The official creator docs describe Katran as invite/batch access rather than a generally open product. They advertise niche research, idea selection, reel/carousel creation, approval-first drafts, and Instagram autopilot after 10 consecutive approvals. YouTube uploads still require approval and are not covered by Instagram autopilot. The pre-order page advertises Auto DM and Kestrel research but says there is no fixed access date; the terms explicitly warn that features including Auto DM may still be in development. Treat these as vendor claims, not verified generally available capabilities.

The main marketing site shows six named helpers (Kestrel, Quill, Snip, Chief, Pilot and Ping), a six-slide carousel example, podcast clipping, performance views and automated editing. These are product demonstrations and claims, not independent acceptance evidence. "Copy the edit of a creator you name" remains marked Coming soon. The separate Katran Business table distinguishes "Works today" from "Coming soon"; do not merge Business availability with Creator pilot access.

Denza branch update: Carousel Studio now has a cloud workflow, source/topic binding, six original 1080×1350 PNG slides, a manifest/ZIP artifact, per-slide review metadata and no automatic publishing. This is a meaningful partial match for the advertised carousel workflow, but it does not yet include niche trend research, performance feedback loops, page-specific carousel style learning, or scheduled publishing.

Sources checked: https://katran.solodac.com/docs, https://katran.solodac.com/preorder, https://katran.solodac.com/, https://katran.solodac.com/terms.

## Katran status observed on the official pages

### Creator pilot

- The creator product is described as private use / pilot access opening in batches.
- The documented setup calls for an Instagram professional account linked to a Facebook Page and a Mac/Windows computer with Claude Code on the user's own paid AI plan.
- Approval is the default. The docs say Instagram autopilot unlocks after 10 consecutive approvals; YouTube uploads still require approval.
- The creator page describes niche research, reel creation, voiceover-to-video, reference-reel editing, live-stream clipping, page-specific style memory and topic-to-carousel.
- The same creator page says long-form YouTube videos and Instagram carousels are coming next to the pilot. Therefore those should not be counted as shipped pilot capabilities solely from the promotional description.

### Katran Business

The official Business page separately labels these as 'Works today': multi-video upload (up to 20), upload first and choose a page later, automatic editing of talking footage (silence/filler trimming, vertical or square framing, captions and loudness leveling), page-specific editing style, planned dates followed by human approval, and long-video clips.

That same status table labels Google Drive import and automatic posting at planned times as 'Coming soon'. The marketing page also displays carousel and auto-DM workflows, but they should remain advertised/demo claims unless the Business status table or product documentation explicitly marks them live.

## Denza AI — 12-capability audit

The prior repository audit recorded **0/12 capabilities as strictly complete on canonical main**; some had foundations or partial implementations. PR #51 and PR #52 are still open and unmerged, so their work is not yet part of canonical main.

| # | Capability | Denza status at this checkpoint |
|---|---|---|
| 1 | Niche research and ideas | Partial foundation; not completed end-to-end in this batch. |
| 2 | Reel scripting and editing | Existing pipeline foundation; full quality and publishing acceptance still needs audit. |
| 3 | Semantic highlight selection | Implemented on the PR #51/#52 feature branches: transcript-centered ranking and non-overlapping clip windows. Not merged to main. |
| 4 | Reference-reel editing | Not implemented/verified. |
| 5 | Live-stream clipping while the stream runs | Implemented on PR #52 branch: authorized HLS allowlist, bounded 2 MiB streaming playlist reads, same-host segment/key validation, rolling MP4 segments, incremental processing while capture continues, ranked review manifest, checkpointed retry and optional cross-run artifact resume. Not merged to main; real-source end-to-end acceptance remains pending. |
| 6 | Voiceover-to-video | Partial foundation; not verified as Katran-equivalent end-to-end. |
| 7 | Per-page style brain | Partial settings/configuration foundation; multi-page persistence and learning loop remain incomplete. |
| 8 | Instagram/YouTube OAuth | Partial/manual integration foundation; complete user-facing OAuth and token lifecycle not verified. |
| 9 | Approval and scheduling | Partial. Per-clip Approve/Reject review records exist on PR #52; no integrated posting scheduler/approval-to-publish workflow is complete. |
| 10 | Comment-to-DM | Partial/unverified; no complete platform integration acceptance test. |
| 11 | Topic-to-carousel | Partial on PR #52 branch: six-slide cloud generation, source/topic binding, PNG/manifest/ZIP artifact and per-slide review metadata. Not merged to main; visual and real-run acceptance pending. |
| 12 | Connected analytics and trend feedback | Partial/unverified; no complete connected feedback loop. |

## Live HLS playlist resource-bound checkpoint

- HLS media playlists are streamed with redirects disabled and bounded connect/read timeouts.
- Oversized declared Content-Length is rejected before reading; chunked bodies are capped at 2 MiB during streaming, so the response is never buffered without a limit.
- Playlist parsing validates the HLS signature, rejects master playlists, and requires every segment/key URI to remain on the same explicitly allow-listed HTTPS host on the standard port, without embedded credentials; malformed URL authorities are rejected cleanly.
- Unit coverage includes declared-size rejection, chunked-size rejection, redirects, cross-host references and the bounded capture pipeline. Real-source end-to-end live acceptance remains pending and must use a stream the project owner is authorized to capture.

## Verified additions on PR #51/#52 feature branches

- Long-video transcription and transcript-ranked clip selection.
- Vertical MP4 exports with burned-in captions, SRT sidecars and a review manifest.
- Cloud GitHub Actions worker and Clips Library upload/job/artifact flow.
- Inline artifact MP4 preview and per-clip SRT download.
- Per-clip Approve/Reject records saved to data/clip-reviews/; these records do not publish clips.
- OpenCV Haar face-aware crop with a center-crop fallback.
- Transcript/VAD-based trimming of quiet clip beginnings/endings.
- Authorized live HLS capture with bounded 2 MiB playlist streaming, incremental segment processing, SHA-256 checkpoints, bounded per-segment retries, and cross-run resume from a retained Actions artifact.
- Internal pause removal with synchronized video/audio cuts and SRT timeline remapping.
- Persistent video-job status writes retry GitHub content-SHA conflicts at most three times by re-reading the latest record, with regression coverage for successful concurrency recovery and bounded conflict exhaustion. The queue enforces valid forward lifecycle transitions, blocks reopening completed jobs, and allows explicit retry of failed jobs. Worker dispatches also bind to the persistent queue: before downloading/capturing, the worker verifies the saved source URL, source field and worker type, and records the Actions run ID when execution begins. Carousel dispatches additionally bind the topic to the saved queue record; generated slides remain awaiting human review, and approval decisions are metadata only.
- Telegram remains text-only for operational alerts; video assets stay in the Clips Library/artifacts.
- Dashboard job operations on PR #52 now include explicit long-video `processing` state, active workflow step/progress visibility, guarded retry for failed jobs, delayed redispatch for stale queued jobs, and persistent recent job history with retained artifact ZIP download links. These are operational reliability additions, not new items in the 12-capability parity denominator.

The latest test run covering face-aware reframing and quiet-edge trimming passed the JavaScript syntax check and complete Python unit test suite. The README-only documentation update followed that tested code commit.

## Next gaps

1. Complete real-source end-to-end acceptance for live capture, worker dispatch, artifact restore and resume; PR #52 is still unmerged.
2. Complete per-page style profiles and reference-reel workflows.
3. Complete OAuth, scheduling, comment-to-DM and connected analytics integrations.
4. Build topic-to-carousel generation and review.
5. Bring PR #51/#52 changes into canonical main before claiming shipped parity.

Do not quote a single parity percentage until every capability has explicit acceptance tests on the canonical main branch.