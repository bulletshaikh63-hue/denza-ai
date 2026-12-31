# DENZA AI — 12-feature independent parity execution

Updated: 31 December 2026

## Rules
- Build native DENZA implementations; do not copy Katran/SoloDac source, private prompts, assets, or branding.
- Keep human approval before publishing. Instagram autopilot remains opt-in and gated; YouTube publishing remains manual.
- Use only user-owned/licensed media and authorized accounts/streams.
- Mark a feature production-ready only after merged code, passing CI, configured providers/permissions, and documented end-to-end acceptance.
- User does not need to write code; changes are managed through the connected GitHub repository and reviewed pull requests.

## The 12 feature groups

| # | Feature | Current evidence on main | Remaining acceptance/work |
|---|---|---|---|
| 1 | Niche research, trends and competitor/page baselines | RSS/news ranking, YouTube public channel/video baseline, imported page metrics | Supported Instagram data/permissions, more complete research-to-idea flow |
| 2 | AI Reels/Shorts generation | Research → script → QC → voice/captions → visuals → render → approval backend | Real provider/account acceptance and quality review |
| 3 | Voiceover-to-video sync | Word-timed captions, timeline remapping, voiceover mux workflow | Owned/licensed footage/music end-to-end acceptance |
| 4 | Reference video/Reel analysis | Authorized reference analysis and original recreation guidance | End-to-end media acceptance; no copying protected expression |
| 5 | Live/VOD highlight clipping | Allowlisted HLS capture, checkpoints and resumable worker work | Resolve stacked PR dependencies, test authorized stream end-to-end |
| 6 | Topic-to-carousel | Original slide copy, QC, PNG/ZIP export | Licensed/owned photo sourcing and in-dashboard preview |
| 7 | Per-page persistent brand/style memory | Isolated profiles and approval-gated evidence feedback | Finish profile UI/integration and multi-page acceptance |
| 8 | AI scripting/planning in page voice | Profile overlay and multi-agent backend work | Verify complete integration on main and page-by-page acceptance |
| 9 | Semantic highlight detection/ranking | Provider scoring with transcript heuristic fallback | Configured provider acceptance and editorial review |
| 10 | Unified board, calendar, approval and audit | Board/calendar, due-for-review queue and tamper-evident audit trail | End-to-end scheduler acceptance; never bypass human approval |
| 11 | Instagram/YouTube publishing | Existing Graph/API paths and human gates | OAuth lifecycle, permission/token rotation, real account acceptance |
| 12 | Analytics and feedback loop | CSV provenance, page/platform baselines, approved feedback and cohort checks | Live insights ingestion and analytics-to-research integration |

## Fresh public Katran benchmark (31 Dec 2026)
Official public pages describe:
- Six helpers/roles: Kestrel (research), Quill (planning/writing), Snip (editing/captions/music), Chief (quality/trend checks), Pilot (approval/scheduling/publishing), Ping (DM/link replies).
- Research, competitor/page baselines, Reels/Shorts, voiceover video, reference-Reel workflows, live-stream clipping, carousels, page memory, approval-first workflow, 10-consecutive-approval Instagram autopilot, analytics/performance display and DM/comment replies.
- Public product pages distinguish current features from coming-next features, including long-form YouTube and Instagram carousel workflows on one page. Marketing statements are not independently verified product-performance evidence.

## Immediate blockers verified from GitHub
- Repository: `bulletshaikh63-hue/denza-ai`, default branch `main`; connected GitHub permissions include push/admin.
- PR #83 (`Harden analytics configuration validation`) is open and mergeable. Its six feature CI workflows: five completed successfully; Cloud video worker CI was still in progress at last check. Do not merge until it finishes successfully.
- Open/stacked PR work is not counted as shipped until dependency-aware integration, merge, and fresh required CI.

## Acceptance checklist for each feature
1. Code integrated on main.
2. Unit/integration tests cover success, failure and permission boundaries.
3. Relevant GitHub Actions checks pass on the exact candidate commit.
4. Provider credentials and platform permissions are configured by the account owner (never paste secrets into chat or source).
5. End-to-end test uses owned/licensed assets and authorized accounts.
6. Human approval, auditability, retries and safe failure behavior are demonstrated where applicable.

## Progress scoring
The previously recorded 62.5% Katran comparison and 60% overall DENZA project estimate are provisional engineering estimates, not independently re-audited production-parity scores. This document does not raise either score. Recalculate only after the above evidence is refreshed; open PRs, demos, mock data and unconfigured integrations do not earn production-complete credit.

## Next execution order
1. Finish PR #83 CI and merge only if all six workflows pass.
2. Resolve and integrate stacked long-video and per-page-profile PR dependencies without counting them early.
3. Close carousel media provenance/preview gaps.
4. Complete supported account connection and live analytics integrations.
5. Run real-device, real-account and authorized-media acceptance across all 12 features.
