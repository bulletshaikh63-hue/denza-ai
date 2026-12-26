# Katran feature-parity audit

Audit date: 2026-12-27 (rechecked)

This compares public SoloDac/Katran product and documentation claims against code and tests visible in this repository. Public marketing statements are not treated as proof that a feature is generally available or technically verified.

## Publicly described capabilities and availability

- The current Katran homepage describes a cloud-running workflow with six helper roles (research, writing, editing, checking, posting and messaging), page-specific style settings, trend research, reels, carousels, and an approval-first board. It labels named-creator edit copying as coming soon.
- The current docs describe Instagram Professional account setup, approval-first drafts, and opt-in Instagram autopilot after 10 consecutive approvals; YouTube uploads still require per-video approval.
- Katran Business' current public matrix labels batch uploads (up to 20), upload-first/page-later, own-footage auto-edit, page style settings, planned dates with approval, and long-video clipping as working today. It labels Google Drive ingestion and automatic posting at planned times as coming soon.
- The current privacy page describes optional Auto DM/comment/message handling that is not yet open to every account. The terms say Katran is in pilot and require account managers to be at least 18.
- Public claims, pilot availability, and implementation details are not independently verified by this repository. Do not copy competitor workflows that would require private-feed scraping or unapproved access; DENZA must use authorized APIs and explicit account-owner permissions.

## DENZA evidence snapshot

| Capability | DENZA evidence in this repository | Status |
|---|---|---|
| Completed authorized recording ingestion | Local file, owner/account match, completion and literal authorization checks; source SHA-256 recheck | Implemented with tests |
| Recording persistence | Account-scoped filesystem vault, streaming put/materialize, SQLite reference registry, integrity checks | Implemented in draft PR #25; CI pending |
| Live-stream clipping while stream runs | No live capture/stream ingest implementation verified | Not implemented |
| Reference-reel analysis | Reference URL/brief foundations exist; full end-to-end workflow not verified | Partial |
| Own-footage auto-edit | Renderer, transcript/clip foundations exist; complete user workflow and real provider integration not verified | Partial |
| Per-page style brain | Page-brain foundation exists; end-to-end isolation and UI coverage not fully verified | Partial |
| Approval-first publishing | Approval and scheduling foundations exist; live platform integration not verified | Partial |
| Niche/competitor trend research | No complete authorized live research pipeline verified | Not complete |
| Topic-to-carousel | No complete research-to-render and QC workflow verified | Not complete |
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
