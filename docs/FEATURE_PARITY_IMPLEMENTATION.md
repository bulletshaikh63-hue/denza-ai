# Denza 12-feature parity implementation

This is an independent Denza implementation of comparable creator-workflow capabilities. It does not copy Katran/SoloDac source code, private prompts, assets, or branding.

## Feature map

| # | Capability | Denza implementation in this branch | Status / remaining acceptance |
|---|---|---|---|
| 1 | Niche research, trends and competitor/page baselines | RSS/news discovery, relevance/recency ranking; official YouTube Data API v3 public channel profile, recent-video medians and explainable 1.5× above-usual flags; per-page metrics CSV baseline | Partial. Instagram competitor/page API baselines and live platform insights are not connected. |
| 2 | AI short-form Reel generation | Existing research → script → QC → TTS/captions → visuals → FFmpeg render → approval pipeline | Implemented backend. Real account/page acceptance and provider-key testing remain. |
| 3 | Voiceover-to-video synchronization | Word-timed captions, long-video timeline remapping, dedicated release-asset voiceover mux workflow | Implemented backend. Real licensed video/audio pair acceptance remains. |
| 4 | Reference-Reel analysis/recreation | Authorized release-asset analysis, transcript/structure report and fresh recreation guidance | Partial. It deliberately does not copy dialogue, exact edits, music or visuals; real media acceptance remains. |
| 5 | Livestream/VOD highlight clips | Secure long-video worker, allowlisted HLS capture, incremental processing, checkpoints and resumable review artifacts | Partial. Real authorized stream test and artifact restore acceptance remain. |
| 6 | Topic-to-carousel | Provider-backed original slide copy, QC, PNG/ZIP renderer and approval-gated workflow | Partial. Licensed/owned photo sourcing and final dashboard preview remain. |
| 7 | Persistent per-page brand/style memory | Isolated page profiles with brand voice, audience, captions, framing and style presets; CSV-derived hook/pillar feedback can be explicitly approved into the matching page profile | Partial. The learner is implemented with page/evidence validation and independent-cohort comparisons; persistent profile UI/integration and manual multi-page acceptance remain pending merge/acceptance. |
| 8 | AI scripting/planning in configured page voice | Page profile is overlaid into Brain before script/team generation; five agents and two judges remain approval-gated | Implemented backend. Manual multi-page acceptance remains. |
| 9 | Semantic highlight detection/ranking | Optional Gemini/Grok/Groq semantic scoring with transparent transcript heuristic fallback and per-clip reason | Partial. Semantic provider scoring requires configured provider keys; manual editorial acceptance remains. |
| 10 | Unified approval board, calendar and audit trail | Existing approval/reject/regenerate board plus page/platform calendar entries and visible audit events for draft/approved slot creation; scheduling requires human approval | Partial. A five-minute GitHub Actions monitor moves due, human-approved calendar entries into a `due_for_review` queue; it never publishes. The workflow's scheduled execution begins only after merge to the default branch. Audit JSON remains repository-editable, not tamper-proof. |
| 11 | Safe Instagram/YouTube publishing | Existing YouTube refresh-token upload and Instagram Graph publishing; human approval; Instagram autopilot disabled by default and gated behind 10 consecutive approvals | Partial. Instagram token lifecycle/permission verification and production OAuth disconnect/rotation still require account setup and acceptance. YouTube remains manual for autopilot. |
| 12 | Per-page analytics feedback loop | CSV insights import, account/platform-isolated median baselines, above-usual signals and explicit human-approved page feedback; content-pillar and hook suggestions compare a labeled cohort only against other labeled posts from the same page/platform (with a separate minimum sample threshold), and expose comparator sample size, median and basis; the learner independently requires fresh, timezone-stamped CSV provenance, rejects invalid/future post dates, and rechecks the import timestamp at approval time (not future-dated and no more than 30 calendar days old); provenance records CSV origin, import time, coverage, parseable date range and fresh/stale/unknown status | Partial. Dashboard displays the local import timestamp and latest-post freshness without implying a live API connection; live insights ingestion and production account acceptance remain unconnected. |

## Safety and publishing gates

- New content remains in human review by default.
- Instagram autopilot requires explicit enablement, ten consecutive human approvals, the Instagram autopost toggle and configured Instagram credentials.
- Rejecting or regenerating content resets the consecutive approval streak.
- When autopilot is eligible, it is Instagram-only. YouTube remains a manual action.
- Reference analysis is for user-owned or licensed material and produces original creative guidance.
- HLS capture requires an explicit exact-host allowlist and public-IP DNS validation.
- Analytics never invents reach or view counts; the dashboard labels imported metrics as non-live.

## Dashboard

The mobile dashboard now exposes Research, Video Lab, Calendar and Analytics alongside Board, Brain, Create, Carousel and DM Drafts. DM helpers include account/permission-checked keyword-triggered reply drafts; sending remains disabled. Workflow dispatches require the existing GitHub connection. Research, long-video, reference analysis, voiceover sync and live capture create GitHub Actions artifacts for review.

## Analytics provenance update

- CSV analytics now return explicit source, non-live status, import timestamp, row/account/platform coverage, parseable post-date range, invalid/future date count and latest-post freshness.
- Freshness is fresh (latest parseable post within 30 days), stale (older than 30 days), or unknown (no usable date); the Python helper accepts a bounded 1–365 day threshold.
- The dashboard shows CSV provenance, local import time, latest-post age and post-date range. Older browser imports without an import timestamp are labelled unavailable.
- Automated regression tests cover fresh, stale, unknown and invalid-threshold cases, and stale/unknown feedback-approval gating. PR #78 was squash-merged to `main` as `047f880f495438d078625755ca73ce4ce49f82d1` after all six feature CI workflows passed; the Android APK workflow also passed on the PR head. Real account insights API acceptance remains outstanding.

## Verification

- Full Python unit suite: 128 tests passed in the recorded CI run.
- Python compile check: passed.
- Dashboard JavaScript syntax check: passed.
- Android APK build: passed for corrected commit `62d1f8e8cd95df5ad7ab5d5f6be0a8559cc3092f` (GitHub Actions run `52937617619`).
- Manual acceptance of real social accounts, licensed assets, live streams and OAuth permissions has not been performed.

## Latest merged update — 31 December 2026

- PR #78 (`Add analytics import provenance and freshness indicators`) merged to `main` as `047f880f495438d078625755ca73ce4ce49f82d1`.
- Six feature CI workflows passed on the PR head; the Android APK workflow passed on the same head.
- Feature 12 remains partial because live platform insights ingestion and production account acceptance are not connected.

## Remaining work

1. Add supported Instagram insights API ingestion and full account connection lifecycle; public YouTube competitor baselines are now implemented through the official API.
2. Add licensed/owned carousel image sourcing and inline Clips Library artifact preview.
3. Expand competitor/page baseline coverage to supported Instagram public/account data where official APIs and permissions allow.
4. Connect analytics-derived suggestion generation to the approval-only page feedback learner; add analytics-to-topic recommendations after live data permissions and provenance are available.
5. Complete real-device, real-account and authorized-media manual acceptance.


## Latest verified main-branch updates — 31 December 2026

- PR #81 merged to main as `45b31a7ac5a3520952fed953dfc24ff6cf7831d3`: approval-time analytics evidence freshness is rechecked; future-dated and imports older than 30 calendar days are rejected.
- PR #82 merged to main as `ceb7ba78be50e9c25a585a518c4c17a6f3c33dc4`: hook/content-pillar suggestions compare a candidate cohort against distinct labeled posts from the same page/platform, enforce minimum sample sizes on both groups, and expose comparison sample count, median and basis.
- All six feature CI workflows passed on PR #82. Android debug APK workflow run `52944931710` completed successfully.
- PR #52 cloud long-video worker and PR #53 per-page style dashboard remain open stacked work; neither is counted as merged functionality. Real-account, licensed-media and live-stream acceptance remains outstanding.


## Latest verified main-branch update — 31 December 2026 (PR #87)

- PR #87 merged to `main` as `45df615abdf0b41e62c4312a3fc8e252ba1421bc`: the five-agent/two-judge orchestration now validates provider containers and hard-blocks publisher outputs that request publish/send/autopost or disable human approval.
- All six required feature workflows passed on the PR head before merge: Cloud video worker, Authorized live worker, Per-page profiles, Long video engine, Denza parity feature and Katran parity integration CI.
- This hardens the publishing safety boundary; it does not complete another end-to-end capability group or prove production account acceptance.
- PR #45 was closed as superseded after confirming the current `main` already contains the DM Drafts view, local draft composer, preview/copy UI and associated styles. Its stale branch was 6 commits ahead and 153 behind main and reported a dirty merge state; no duplicate merge was attempted.
