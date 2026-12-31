# Denza feature parity tracker

Last reviewed: 31 December 2026. Denza implements independent equivalents; it does not copy Katran/SoloDac proprietary code, prompts, assets or branding.

See [12-feature implementation and acceptance matrix](FEATURE_PARITY_IMPLEMENTATION.md) for evidence and remaining limitations.

| # | Capability | Current Denza status |
|---|---|---|
| 1 | Niche research, trend discovery and competitor/page baselines | Partial — RSS/news ranking, official YouTube public-channel baselines and imported page metrics; Instagram competitor/insights API acceptance remains open |
| 2 | AI short-form Reel generation | Backend implemented; real account acceptance pending |
| 3 | Voiceover-to-video synchronization | Backend workflow implemented; real media acceptance pending |
| 4 | Authorized reference-Reel analysis/recreation | Partial — original structural brief; no copied dialogue/edits |
| 5 | Livestream/VOD ingestion and highlight clips | Partial — cloud worker, allowlisted HLS capture and resume; real-stream acceptance pending |
| 6 | Topic-to-carousel with QC and export | Partial — copy/QC/PNG/ZIP; licensed image sourcing and inline preview pending |
| 7 | Persistent per-page brand/style memory | Partial — isolated profiles; CSV-derived hook/pillar suggestions can be manually approved into the exact matching page profile |
| 8 | AI scripting/planning in each page's voice | Backend implemented via profile overlay and agent pipeline |
| 9 | Semantic highlight detection/ranking | Partial — provider-assisted scoring with heuristic fallback |
| 10 | Unified approval board, calendar and audit trail | Partial — approval board/calendar, idempotent due-for-review monitor and SHA-256 chained audit events are merged; hash chain is tamper-evident, not tamper-proof, and does not publish |
| 11 | Safe Instagram/YouTube publishing and OAuth lifecycle | Partial — existing publishing paths and human gates; Instagram token lifecycle/permissions need acceptance |
| 12 | Per-page analytics and feedback loop | Partial — CSV insights and account-isolated baselines; dashboard approval writes hook/pillar feedback to the exact matching GitHub page profile; live insights API pending |

## Latest implementation note — 31 December 2026

- Added page-scoped feedback evidence validation: explicit human approval, matching page identity, supported platform, minimum sample count, finite above-baseline uplift and bounded preference values.
- Connected positive CSV-derived hook/pillar suggestions to a dashboard approval action. The action requires the selected Page Profile ID to exactly match the CSV account ID and writes only to that page's GitHub style profile.
- Added regression coverage for invalid evidence and page isolation, plus integration assertions for the dashboard-to-GitHub path.
- PR #74 (tamper-evident approval calendar audit trail) merged to `main` as `201c18e599a8e1f04a4d34bdc29ca908e81728e8` after all six PR checks passed: Denza parity feature, Katran parity integration, Long video engine, Cloud video worker, Per-page profiles and Authorized live worker CI.
- The Android APK workflow for the merge commit was queued at the time of this review; it is not counted as passed until GitHub reports success.
- Real account, OAuth, live-stream and licensed-media acceptance remain outstanding.
- Real account, OAuth and licensed-media acceptance remain outstanding.

## Guardrails

- Human approval is the default.
- Instagram autopilot is disabled by default and requires explicit enablement, 10 consecutive human approvals, the Instagram toggle and valid credentials.
- Reject/regenerate resets the approval streak.
- Eligible autopilot is Instagram-only; YouTube remains manual.
- Do not show demo counts or fabricate analytics.
- Only process user-owned/licensed media and explicitly allowlisted live sources.
- Mark a capability complete only after implementation, automated tests, successful CI and documented manual acceptance.

## Official public references

- https://katran.solodac.com/
- https://katran.solodac.com/docs
- https://solodac.com/
- https://katran.solodac.com/terms
- https://katran.solodac.com/privacy


## Latest implementation update — 31 December 2026

- PR #78 merged as `047f880f495438d078625755ca73ce4ce49f82d1`: analytics CSV provenance, coverage, import timestamp and freshness metadata now appear in Python results and the dashboard; fresh/stale/unknown and invalid-threshold regression tests are included. Six feature CI workflows and Android APK workflow passed on the PR head. Live insights API remains unconnected.

- Added a five-minute GitHub Actions calendar monitor that scans persisted calendar entries.
- Due entries move idempotently from `scheduled` to `due_for_review` only when `human_approved` is explicitly true.
- Added the `calendar-review-due` CLI command and regression tests for due detection, idempotency and the approval gate.
- The monitor does not publish, upload or send content. A person must still review and perform the final publishing action.
- PR #74 added SHA-256 hash chaining for new calendar audit events and integrity checks before calendar writes. Older records remain labelled legacy/unverified; a repository owner can still rewrite the full chain.


## Public Katran comparison refresh — 31 December 2026

This comparison is based on public Katran/SoloDac product pages, not private pilot access or source code. Public pages advertise niche idea research, page-style memory, approval-first reels, 10-approval Instagram autopilot, synced voiceover edits, reference-reel workflows, live-stream clipping, carousels, a multi-role team, research/competitor baselines, analytics and DM/comment automation. Some public pages distinguish current pilot features from coming-next features; claims are not treated as independently verified performance.

Denza has native work in all 12 capability groups, but several remain partial or depend on unmerged stacked PRs, external credentials, licensed media, or real-account acceptance. Therefore this tracker intentionally does not claim 100% feature parity. The latest merged calendar audit improvement is included above. See the 12-feature implementation matrix for per-capability limitations.

Sources: https://katran.solodac.com/ ; https://solodac.com/katran ; https://katran.solodac.com/terms

## Verified update — 31 December 2026 (after PR #81 and #82)

- PR #81 merged to main as `45b31a7ac5a3520952fed953dfc24ff6cf7831d3`: page-memory feedback approval now rechecks the evidence import timestamp at approval time and rejects future-dated or more-than-30-calendar-day-old imports.
- PR #82 merged to main as `ceb7ba78be50e9c25a585a518c4c17a6f3c33dc4`: hook/content-pillar cohorts are compared only against distinct labeled posts from the same page and platform; both cohorts need the configured minimum sample size, and comparator sample count, median and basis are exposed.
- All six feature workflows passed for PR #82: Katran parity integration, Cloud video worker, Denza parity feature, Long video engine, Per-page profiles and Authorized live worker CI.
- Android debug APK workflow run `52944931710` completed successfully (Build debug APK).
- These checks verify the tested commits only. Real Instagram/YouTube account acceptance, live insights ingestion, OAuth lifecycle, licensed-media acceptance and live-stream end-to-end acceptance remain outstanding. Open stacked PRs are not counted as merged/main functionality.
- PR #52 (cloud long-video worker) remains open and is not merged; its current base/mergeability needs dependency/conflict resolution and a fresh full required-workflow run before it can be safely merged.


## Verified main-branch update — 31 December 2026 (PR #87)

- PR #87 merged as `45df615abdf0b41e62c4312a3fc8e252ba1421bc` after all six required feature workflows passed.
- The five-agent/two-judge orchestration validates provider containers and enforces a fail-closed Publisher boundary: explicit publish/send/autopost or approval-bypass requests are blocked; human approval remains required and the pipeline result remains unpublished.
- PR #45 was closed as superseded because its DM Drafts UI and local-only composer are already present on main; its stale divergent branch was not merged.
- This is a safety/integration hardening update, not an increase in the 12-feature end-to-end completion score.
