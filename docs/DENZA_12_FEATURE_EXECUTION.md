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
| 5 | Live/VOD highlight clipping | Allowlisted HLS capture, checkpoints and resumable worker code exists in an open PR | PR #52 has unresolved branch divergence; authorized stream end-to-end acceptance remains |
| 6 | Topic-to-carousel | Original slide copy, QC, PNG/ZIP export | Licensed/owned photo sourcing and in-dashboard preview |
| 7 | Per-page persistent brand/style memory | Isolated profiles and approval-gated evidence feedback exist in an open stacked PR | PR #53 depends on PR #52; profile UI integration and multi-page acceptance remain |
| 8 | AI scripting/planning in page voice | Profile overlay and multi-agent backend work | Verify complete integration on main and page-by-page acceptance |
| 9 | Semantic highlight detection/ranking | Provider scoring with transcript heuristic fallback | Configured provider acceptance and editorial review |
| 10 | Unified board, calendar, approval and audit | Board/calendar, due-for-review queue and audit events | End-to-end scheduler acceptance; never bypass human approval |
| 11 | Instagram/YouTube publishing | Existing Graph/API paths and human gates | OAuth lifecycle, permission/token rotation, real account acceptance |
| 12 | Analytics and feedback loop | CSV provenance, page/platform baselines, approved feedback and cohort checks | Live insights ingestion and analytics-to-research integration |

## Public Katran benchmark
The official Katran product page describes six helpers/roles: Kestrel (research), Quill (planning/writing), Snip (editing/captions/music), Chief (quality/trend checks), Pilot (approval/scheduling/publishing), and Ping (DM/link replies). It advertises niche research, competitor/page baselines, Reels/Shorts, voiceover video, reference-Reel workflows, live-stream clipping, carousels, page style memory, approval-first publishing, an Instagram autopilot gate after ten consecutive approvals, performance analytics and DM/comment replies. Its Katran Business section labels several features as works today and others as coming soon; vendor marketing is not independent proof of performance.

## Immediate blockers verified from GitHub
- Repository: `bulletshaikh63-hue/denza-ai`, default branch `main`; connected GitHub permissions include push/admin.
- PR #83 (analytics configuration validation) is merged to main. Its previous CI issue is no longer an open blocker.
- PR #52 (cloud long-video worker and Clips Library) was retargeted to `main` during this execution. GitHub reports the branch as diverged: 252 commits ahead and 166 behind main, with `mergeable=false`. Two recorded Python test runs on its head passed, but these are not a fresh complete required-check suite after retargeting. Do not merge until branch history/conflicts are reconciled and fresh required checks pass.
- PR #53 (per-page style profiles) remains stacked on PR #52 and is also reported non-mergeable. Do not merge it before #52 is integrated safely.
- PR #84 is an open documentation-only plan; it is not feature implementation and must not be counted as shipped functionality.

## Acceptance checklist for each feature
1. Code integrated on main.
2. Unit/integration tests cover success, failure and permission boundaries.
3. Relevant GitHub Actions checks pass on the exact candidate commit.
4. Provider credentials and platform permissions are configured by the account owner (never paste secrets into chat or source).
5. End-to-end test uses owned/licensed assets and authorized accounts.
6. Human approval, auditability, retries and safe failure behavior are demonstrated where applicable.

## Progress scoring
The previous 62.5% Katran comparison and 60% overall DENZA AI project estimate are provisional engineering estimates, not verified production-readiness scores. The scores are not increased by open PRs, documentation, demos, mock data, or unconfigured integrations. Recalculate only when implementation, merge, CI and acceptance evidence are refreshed.

## Next execution order
1. Reconcile PR #52 with current main without losing later main-branch work; run all required checks on the resulting candidate.
2. Rebase/retarget PR #53 only after #52 is integrated; verify per-page isolation and dashboard acceptance.
3. Close carousel media provenance/preview gaps.
4. Complete supported account connection and live analytics integrations.
5. Run real-device, real-account and authorized-media acceptance across all 12 features.
