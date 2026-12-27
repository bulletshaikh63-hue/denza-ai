# Katran parity checkpoint — 27 December 2026 (refreshed after per-page style profile implementation)

## Evidence rules

This is a capability comparison, not a claim that Katran's marketing descriptions are independently verified. Katran's own pages distinguish the private creator pilot from Katran Business. The official creator page says access is opening in batches; its documentation says the product is not open to everyone yet. Katran Business publishes a separate feature-status table. Treat items marked 'Works today' there as vendor-reported status, not independent testing.

Official references:
- https://solodac.com/katran
- https://katran.solodac.com/docs
- https://katran.solodac.com/?src=ig-dm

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

The prior repository audit recorded **0/12 capabilities as strictly complete on canonical main**. PR #51, PR #52 and PR #53 remain open and unmerged; branch implementations must not be represented as shipped on canonical main.

| # | Capability | Denza status at this checkpoint |
|---|---|---|
| 1 | Niche research and ideas | Partial foundation; not completed end-to-end. |
| 2 | Reel scripting and editing | Existing pipeline foundation; full quality and publishing acceptance still needs audit. |
| 3 | Semantic highlight selection | Implemented on PR #51/#52 feature branches: transcript-centered ranking and non-overlapping clip windows. Not merged to main. |
| 4 | Reference-reel editing | Not implemented/verified. |
| 5 | Live-stream clipping while the stream runs | Implemented on PR #52 branch: authorized HLS allowlist, rolling MP4 segments, incremental processing while capture continues, ranked review manifest, checkpointed retry and optional cross-run artifact resume. Not merged to main; real-source end-to-end acceptance remains pending. |
| 6 | Voiceover-to-video | Partial foundation; not verified as Katran-equivalent end-to-end. |
| 7 | Per-page style brain | Implemented on PR #53 branch: validated persistent page profiles, dashboard selector/editor, workflow-to-CLI page ID propagation, renderer style overrides, legacy Brain isolation and reload/save browser regression coverage. CI passes; style-learning loop remains incomplete. Not merged to main. |
| 8 | Instagram/YouTube OAuth | Partial/manual integration foundation; complete user-facing OAuth and token lifecycle not verified. |
| 9 | Approval and scheduling | Partial. Per-clip Approve/Reject review records exist on PR #52; no integrated posting scheduler/approval-to-publish workflow is complete. |
| 10 | Comment-to-DM | Partial/unverified; no complete platform integration acceptance test. |
| 11 | Topic-to-carousel | Not implemented/verified. |
| 12 | Connected analytics and trend feedback | Partial/unverified; no complete connected feedback loop. |

## Verified additions on PR #51/#52 feature branches

- Long-video transcription and transcript-ranked clip selection.
- Vertical MP4 exports with burned-in captions, SRT sidecars and a review manifest.
- Cloud GitHub Actions worker and Clips Library upload/job/artifact flow.
- Inline artifact MP4 preview and per-clip SRT download.
- Per-clip Approve/Reject records saved to data/clip-reviews/; these records do not publish clips.
- OpenCV Haar face-aware crop with a center-crop fallback.
- Transcript/VAD-based trimming of quiet clip beginnings/endings and internal pauses, with synchronized video/audio cuts and SRT timeline remapping.
- Authorized live HLS capture with incremental segment processing, SHA-256 checkpoints, bounded per-segment retries, and cross-run resume from a retained Actions artifact.
- Telegram remains text-only for operational alerts; video assets stay in the Clips Library/artifacts.

## Clips Library source-video privacy checkpoint

- Dashboard source upload and pasted Release URL require an unchecked-by-default explicit confirmation explaining that asset access follows repository visibility and that the uploader has permission to upload it.
- The long-video worker resolves private repository release assets through the GitHub API with its short-lived workflow GITHUB_TOKEN, rejects URLs outside the workflow repository, requires HTTPS redirects to approved hosts, and enforces the 500 MB cap. Public repository assets remain publicly accessible.
- The submit handler blocks before any GitHub write unless the confirmation is checked; the browser integration test asserts that an unchecked submission creates no GitHub writes.
- Documentation explains the public/private visibility distinction and recommends a private repository for non-public source footage. Private repository access is controlled by GitHub permissions; it is not end-to-end encryption or a dedicated object-storage service.
- GitHub private-repository asset access is now supported, but private object storage, encryption-at-rest controls beyond GitHub's platform, and automated asset deletion/retention cleanup remain future hardening work. Do not describe this as end-to-end encrypted storage.

## Verified additions on PR #53

- Page profiles stored independently at data/pages/<page_id>/style.json with validation and atomic persistence.
- Dashboard multi-page profile editor and selector, with GitHub Contents API load/save.
- Selected page ID passed through workflow dispatch, Autopilot, CLI and generation pipeline.
- Per-page framing, still-image motion pace, subtitle font, size, color, position and footer overrides.
- Legacy root brain.json remains the fallback and is not mutated by page profile overlays.
- Regression tests cover profile persistence, validation, page isolation, legacy non-mutation and CLI/workflow propagation.
- Headless Chromium browser test saves a profile, reloads the dashboard, restores the saved profile through the selector and verifies workflow dispatch includes the selected page ID.

## Latest verification checkpoint

GitHub Actions run #52105713481 on PR #53 commit 4b59b095 completed successfully:
- Dashboard JavaScript syntax check: passed.
- Playwright browser integration test: passed.
- Complete Python unit test suite, including private asset scope and HTTPS downgrade regression tests: passed.

Android debug APK build #52105645583 on commit 2880bb43 completed successfully, including Gradle build, signing, output verification and artifact upload. This build includes the latest dashboard JS and HTML changes; subsequent changes were limited to the Python downloader and its tests. PR #53 remains open and unmerged.

## Next gaps

1. Complete real-source end-to-end acceptance for live capture, worker dispatch, artifact restore and resume; PR #52 is still unmerged.
2. Implement and test reference-reel editing.
3. Complete OAuth, scheduling, comment-to-DM and connected analytics integrations.
4. Build topic-to-carousel generation and review.
5. Bring PR #51, then PR #52, then PR #53 into canonical main in dependency order before claiming shipped parity.

Do not quote a single parity percentage until every capability has explicit acceptance tests on the canonical main branch.