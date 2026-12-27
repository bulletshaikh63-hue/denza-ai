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
| Completed authorized recording ingestion | Local file, owner/account match, completion and literal authorization checks; source SHA-256 recheck | Implemented with tests |
| Recording persistence | Account-scoped filesystem vault, streaming put/materialize, SQLite reference registry and integrity checks | Draft PR #25 CI passed; persistent-volume deployment and real account integration remain unverified |
| Media failure-path hardening | PR #26 closes temporary descriptors on source-open failures; PR #27 validates byte-limit configuration | PR #26 and #27 CI passed; both remain draft |
| Live-stream clipping while stream runs | No live capture or live stream ingest implementation verified; current Katran page's long-video clipping claim is distinct | Not implemented |
| Reference-reel analysis | PR #29 analyzes user-supplied metadata/transcript only, requires literal authorization and produces an original brief; no frame-level video analysis or URL fetching | Draft implementation; CI pending |
| Topic-to-carousel | PR #28 creates bounded, editable, approval-required text slides through an injected provider; no image design/rendering or UI integration | Draft implementation; CI pending |
| Own-footage auto-edit | Renderer, transcript/clip foundations exist; complete user workflow and real provider integration not verified | Partial |
| Per-page style brain | Page-brain foundation exists; end-to-end isolation and UI coverage not fully verified | Partial |
| Approval-first publishing | Approval and scheduling foundations exist; live platform integration not verified | Partial |
| Niche/competitor trend research | No complete authorized live research pipeline verified | Not complete |
| Analytics feedback | No complete connected-account analytics loop verified | Not complete |
| DM/comment workflows | Draft-only engagement foundations; live authenticated delivery not verified | Partial |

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
