# Katran feature-parity audit

Audit date: 2026-12-27

This compares public SoloDac/Katran product and documentation claims against code and tests visible in this repository. Public marketing statements are not treated as proof that a feature is generally available or technically verified.

## Publicly described capabilities and availability

- Katran's product page describes niche research, reels in a page's style, approval before posting, reference-reel analysis, live-stream clipping, and topic-to-carousel creation. It describes the product as a private pilot opening in batches.
- Katran's documentation describes Instagram Professional account setup, approval-first drafts, and autopilot as opt-in after a stated approval threshold; YouTube uploads still require approval.
- Katran Business' public feature matrix labels batch uploads, upload-first/page-later, own-footage auto-edit, page style settings, planned dates with approval, and long-video clipping as working today. It labels Google Drive ingestion and automatic posting at planned times as coming soon.
- Public claims and pilot availability are not independently verified by this repository.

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
