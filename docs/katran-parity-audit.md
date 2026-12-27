# Katran feature-parity audit

Audit date: 2026-12-27 (rechecked)

This compares public SoloDac/Katran product and documentation claims against code and tests visible in this repository. Public marketing statements are not treated as proof that a feature is generally available or technically verified.

## Publicly described capabilities and availability

- The current Katran homepage presents six helper roles (research, writing, editing, checking, posting and messaging), niche/trend research, reels, carousels, page-specific style settings, and an approval-first board. Named-creator edit copying is explicitly marked coming soon.
- The homepage's sample board and reel workflow are illustrative product claims, not independent proof of general availability.
- Katran Business' current public matrix labels batch uploads (up to 20), upload-first/page-later, own-footage auto-edit, page style settings, planned dates with approval, and long-video clipping as working today. Google Drive ingestion and automatic posting at planned times are marked coming soon.
- The privacy page says Auto DM/comment/message handling is optional and not yet open to every account. It describes encrypted provider tokens and use of third-party AI providers for quality checks; data handling and provider terms should be assessed before any equivalent DENZA integration.
- Public claims, pilot availability, and implementation details are not independently verified by this repository. DENZA must use authorized APIs and explicit account-owner permissions.
- Public claims, pilot availability, and implementation details are not independently verified by this repository. Do not copy competitor workflows that would require private-feed scraping or unapproved access; DENZA must use authorized APIs and explicit account-owner permissions.

## DENZA evidence snapshot

| Capability | DENZA evidence in this repository | Status |
|---|---|---|
| Completed authorized recording ingestion | Local-file ownership, completion and literal authorization checks; SHA-256 source identity | Implemented with tests |
| Private recording persistence | Account-scoped streaming vault, verified restore, SQLite recording references | Draft PR #25; CI passed, persistent-volume deployment and real authenticated session integration remain unverified |
| Storage hardening | PR #26 closes temporary descriptors on open failures; PR #27 validates size-limit configuration | CI passed; draft, not merged |
| Reference-reel analysis | PR #29 accepts user-supplied metadata/transcript, requires authorization and returns an original brief | Draft; no video download, frame analysis or source-platform integration |
| Topic-to-carousel | PR #28/#33 provider-backed editable slide copy; PR #32 PNG/ZIP export | Draft; no topic research, licensed-photo retrieval, carousel QC or dashboard integration |
| Per-page style brain | PR #30 adds page-isolated settings; PR #31 applies aspect ratio and caption font/color/size/position; PR #34 applies cut-style duration windows to authorized recording clips | Draft; no dashboard page selector; music volume is stored but not yet applied |
| Batch media ingestion | PR #36 streams 1–20 owner-authorized local files to private vault with per-file outcomes | Draft; no mobile upload UI or upload-first/page-later board |
| Live-stream clipping while stream runs | No live stream ingest/capture implementation verified; only completed owner-authorized local recordings are accepted | Not implemented |
| Voiceover-only 16:9 YouTube workflow | Existing voice/TTS and rendering pieces; no complete voiceover-input-to-16:9 workflow verified | Partial |
| Own-footage auto-edit | Transcript/clip ranking and approval-gated local rendering foundations | Partial; provider and UI workflow not end-to-end |
| Approval-first publishing | Approval and scheduling foundations plus OAuth/session building blocks | Partial; live provider login, consent UI, real account tests and production publishing not verified |
| Niche/competitor trend research | No complete authorized live trend-data pipeline verified | Not complete |
| Analytics feedback | PR #35 stores page-isolated metrics and keeps live API data separate from sample data | Draft; no connected analytics API adapter or dashboard |
| DM/comment workflows | Draft-only engagement foundations | Partial; no live authenticated delivery |

## Verification rules

1. Mark a feature complete only when canonical source code, focused tests, integration tests where practical, and CI pass.
2. Label mocked provider behavior separately from live authorized API verification.
3. Do not claim live OAuth, platform posting, private-feed access, live stream capture, or production deployment without credentials and observed successful tests.
4. Keep all publishing approval-gated. Do not enable autopilot merely to match a competitor's marketing claim.
5. Re-audit this matrix after meaningful feature batches; do not infer parity from PR count or code volume.


## Re-audit references (2026-12-27)

- Official homepage and Business feature matrix: https://katran.solodac.com/ — current page distinguishes working-today items from Google Drive ingestion and scheduled autoposting marked coming soon.
- Official docs: https://katran.solodac.com/docs — Instagram approval-first workflow; opt-in autopilot after 10 consecutive approvals; YouTube remains manually approved.
- Official privacy page: https://katran.solodac.com/privacy — describes token storage, platform data categories and limited Auto DM availability.
- Official terms: https://katran.solodac.com/terms — describes pilot status, age/authority requirement and account-holder responsibility.

This is a public product-claim audit, not an independent test of Katran's private implementation. DENZA status remains determined by repository code, tests, CI and authorized live integration evidence.

## Re-audit update (2026-12-27, official pages rechecked)

The current official homepage describes reference-reel input, live-stream link clipping while the stream runs, topic-to-carousel generation, per-page style memory, and an approval-first publishing board. It also labels named-creator edit copying as coming soon. The Business feature matrix separately marks batch upload (up to 20), upload-first/page-later, own-footage auto-edit, per-page style settings, planned dates with approval, and long-video clipping as working today; Google Drive ingestion and automatic posting at planned times remain marked coming soon. The docs say Instagram autopilot is opt-in after 10 consecutive approvals and YouTube uploads always wait for approval. The terms still describe Katran as a pilot; therefore marketing capability claims and broad availability are distinct.

Current DENZA OAuth work adds provider identity verification hooks, concrete Google JWKS and Meta debug-token verifiers, OIDC nonce binding, KMS associated-data context, and explicit account-link registry foundations. The account-link registry now has tests for consent, email non-linking, provider/account uniqueness, persistence, unlink scope, and concurrent link races. This does not close the publishing item: the live provider login, consent UX, authorized account linking in a deployed host, platform permission review, and real-account integration tests remain unverified.

Sources rechecked: https://solodac.com/katran ; https://katran.solodac.com/docs ; https://katran.solodac.com/terms ; https://katran.solodac.com/privacy ; https://katran.solodac.com/ .


## Re-audit update (2026-12-27, fourth-milestone checkpoint)

The official homepage and Business feature matrix were rechecked. The public Business matrix still distinguishes working-today items (batch upload up to 20, upload-first/page-later, own-footage auto-edit, page style settings, approval-based scheduling, and long-video clipping) from coming-soon items (Google Drive ingestion and automatic posting at planned times). The homepage presents niche research, carousels, page-specific style, approval-first review, and optional messaging; named-creator edit copying remains coming soon. The current privacy page says Auto DM is not open to every account and describes third-party AI processing for QC. Treat these as current public claims, not independently verified implementation.

DENZA progress in this four-milestone batch:
- PR #26: media temp-descriptor cleanup; CI passed.
- PR #27: strict media size-limit configuration; CI passed.
- PR #28: provider-injected, approval-required text carousel drafts; checks are still running.
- PR #29: authorized metadata/transcript-based reference analysis; checks are pending/running.
- PRs #25–#29 remain draft/stacked; none is merged into `main`. The canonical `main` branch and the new parity work must not be conflated.

Priority order:
1. Finish CI review for PRs #28 and #29, fix any failures, then integrate the approved text outputs into the canonical dashboard/CLI.
2. Build per-page style configuration with strict account/page isolation and UI coverage.
3. Add authorized trend research and analytics feedback with clearly labeled live versus sample metrics.
4. Complete real OAuth consent/session wiring and provider-owned integration tests before claiming connected publishing.
5. Keep live-stream ingestion limited to recordings supplied by the owner or authorized platform exports; do not add unauthorized capture or private-feed access.

Rechecked public sources: https://katran.solodac.com/ ; https://katran.solodac.com/privacy ; https://katran.solodac.com/docs .


## Re-audit update (2026-12-27, current official pages rechecked)

The current SoloDac product page describes reference-reel analysis, live-stream link clipping, voiceover-to-16:9 output, topic-to-carousel generation and per-page brains. That page also says the product is in private use and opening to creators in batches. The separate Katran marketing page describes trend research, carousels and an approval-first board; its Business matrix labels up-to-20 batch uploads, upload-first/page-later, own-footage auto-edit, per-page style settings, approval-based scheduling and long-video clipping as working today, while Google Drive ingestion and automatic posting at planned times are marked coming soon. These are distinct product/availability claims, not independent technical verification.

The current docs say videos wait for approval, Instagram autopilot can be enabled after 10 consecutive approvals, and YouTube uploads always require per-video approval. The privacy page describes YouTube Analytics read-only metrics, encrypted provider tokens, and optional Auto DM that is not open to every account. DENZA should preserve explicit approval, clear data-source labels and account-owner authorization rather than copy any unverified marketing claim.

DENZA batch since the prior checkpoint:
- PR #30–#34: page style settings, rendering integration, carousel image export/provider CLI, and cut-style clip selection.
- PR #35: page-isolated analytics storage with strict live/sample separation.
- PR #36: owner-authorized batch media ingest for up to 20 local files.
- These are stacked draft PRs; none is merged into `main`. CI results must be checked per head commit; pending/in-progress checks are not passes.

Next priority order:
1. Complete CI review for PRs #31 and #34–#36; fix any failures before marking those milestones verified.
2. Wire the page selector/style editor and batch upload UI to the authenticated page brain and private vault.
3. Add provider-backed analytics adapters using only granted platform permissions; never mix sample data into live recommendations.
4. Extend reference analysis and carousel research only through user-supplied media or authorized platform APIs; use original or licensed visuals and add fact/source QC.
5. Keep live-stream processing unimplemented until a compliant, authorized provider/export path and integration tests exist.
6. Complete OAuth consent, token lifecycle, account linking and approval-first publishing with provider-owned test accounts before claiming production connectivity.

Rechecked official sources: https://solodac.com/katran ; https://katran.solodac.com/ ; https://katran.solodac.com/docs ; https://katran.solodac.com/privacy .


## Re-audit update (2026-12-27, four-feature checkpoint: PRs #35–#38)

Official public pages were rechecked:
- SoloDac's product page says Katran is in private use and opening to creators in batches. It advertises reference-reel analysis, live-stream link clipping, voiceover-to-16:9 output, topic-to-carousel generation and per-page brains. These are product claims, not independently verified implementation.
- Katran's separate marketing site shows an illustrative approval-first board, style controls and sample metrics; its Business matrix lists up-to-20 batch uploads, upload-first/page-later, own-footage auto-edit, per-page style, approval-based planning and long-video clipping as working today. Google Drive ingestion and automatic posting at planned times are marked coming soon.
- Current docs say every video waits for approval; Instagram autopilot can be enabled after 10 consecutive approvals, while YouTube uploads always require approval.
- The current terms say account managers must be at least 18 and describe the service as a pilot. Any DENZA deployment must independently apply platform eligibility, consent, privacy and account-owner authorization rules; do not build age-gate bypasses.
- The privacy page describes encrypted Meta/Google tokens, Instagram publishing permissions and YouTube account data. DENZA must request least-privilege scopes and separate live metrics from sample/demo metrics.

DENZA checkpoint:
- PR #34: applies page cut-style settings to clip selection.
- PR #35: account/page-isolated analytics with explicit live/sample separation.
- PR #36: owner-authorized batch local-media ingestion with per-file results.
- PR #37: carousel quality gate before rendering.
- PR #38: phone-accessible manual GitHub Actions workflow for carousel generation; the dashboard does not yet dispatch it directly.
- PR #39: validates and trims carousel topics before any provider request; CI is pending at this checkpoint.
- These are stacked draft PRs. No claim of merge into `main` or production readiness is made.

Priority:
1. Verify CI for PRs #35–#39 and resolve failures before marking them complete.
2. Integrate batch upload, page selector/style editor and carousel artifact retrieval into the mobile dashboard with authenticated, account-scoped APIs.
3. Complete live provider-backed analytics and clearly label sample metrics.
4. Complete OAuth consent/session/token lifecycle and platform-owned integration tests before enabling any publishing path.
5. Keep live-stream URL capture out of scope until a compliant, explicitly authorized provider/export interface is verified.
6. Keep approval gates enabled; do not infer permission to publish from draft generation or a passing quality score.

Official sources rechecked:
- https://solodac.com/katran
- https://katran.solodac.com/
- https://katran.solodac.com/docs
- https://katran.solodac.com/privacy
- https://katran.solodac.com/terms
