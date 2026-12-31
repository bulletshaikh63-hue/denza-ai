# Katran 2026 public-feature benchmark for Denza AI

Audit date: 2026-12-31

Benchmark source:
- https://solodac.com/katran
- https://katran.solodac.com/

This is a public-feature comparison, not a claim of identical internals or guaranteed production equivalence. Denza must remain an independent implementation: do not copy Katran/SoloDac source code, private prompts, assets, or branding.

## Public workflow benchmark

| Area | Katran public description | Denza evidence on main | Status / gap |
|---|---|---|---|
| Niche research | Finds ideas already working in a niche and studies rival pages | RSS/news discovery, YouTube public channel/video baselines, page-isolated imported metrics | Partial: Instagram competitor and live insight coverage need supported API permissions |
| Reels / Shorts | Topic selection, scripts, voiceover, captions, footage and editing | Research-to-script-to-QC-to-TTS/captions-to-visuals-to-FFmpeg approval pipeline | Backend implemented; production account/provider acceptance remains |
| Voiceover video | Voiceover input becomes edited video with footage, captions and music | Word-timed captions, timeline remapping and voiceover mux workflow | Backend implemented; licensed asset end-to-end acceptance remains |
| Reference Reel | Reference input informs source selection and synced captions | Authorized media analysis, transcript/structure brief and original recreation guidance | Partial; must not reproduce protected source expression |
| Livestream clipping | Watches a stream and finds highlight moments | Allowlisted HLS capture, incremental processing, checkpoints and resumable review artifacts | Partial; authorized live-stream acceptance remains |
| Long-form video | Public site lists long-form YouTube as a capability/coming-next item | Cloud long-video worker and Clips Library work exist in open PR stack | Not confirmed integrated on main |
| Carousels | Topic research, slide writing, photos, render and self-check | Provider-backed copy, QC, PNG/ZIP renderer and approval workflow | Partial; owned/licensed image sourcing and dashboard preview remain |
| Page memory | Separate brain per page, learns style and what worked | Isolated page profiles and human-approved evidence-based feedback | Partial; automatic suggestion generation and real-page acceptance remain |
| Quality review | Checks hooks, captions, facts, sound and asset provenance | Existing QC pipeline; five-agent/two-judge work is in open PR stack | Partial; confirm integration and end-to-end review evidence on main |
| Approval and scheduling | Draft board, approval, calendar and autopilot after ten approvals | Human review board/calendar; due-for-review queue; Instagram autopilot gated | Partial; real-account acceptance remains; scheduler does not silently publish |
| Publishing | Instagram autopilot after ten approvals; YouTube still requires manual approval | Instagram Graph and YouTube upload paths; human approval and gated Instagram autopilot | Partial; OAuth/token lifecycle and production account acceptance remain |
| Analytics feedback | Learns from results and improves future ideas | CSV imports, page/platform isolated baselines and explicit approved feedback | Partial; live insights API ingestion remains |
| DM/comment automation | Public site lists auto DM and comment replies | Approval-only keyword-triggered reply drafts on a separate open PR; sending is disabled | Not integrated/production-ready on main |

## Current main-branch evidence

The existing `docs/FEATURE_PARITY_IMPLEMENTATION.md` is the detailed implementation record for the original 12 feature groups. Its recorded verification includes a 128-test Python suite, compile check, dashboard JavaScript syntax check, and an Android APK build for the commit/run identified there. Those historical checks do not prove current production acceptance.

Recent main-branch merges verified in the project history:
- PR #60: session-only GitHub credential security
- PR #61: explainable competitor trend signals
- PR #62: carousel artifact discovery
- PR #69: page-scoped analytics feedback learning and calendar review monitor

Open work must not be counted as shipped merely because a PR exists. The following items remain open or stacked and need dependency-aware integration and fresh CI:
- PRs #64-67: media rights confirmation, upload-first media import, failed-upload cleanup, carousel rights/provenance validation
- PRs #35-44: page-isolated analytics, authorized media ingestion, page style, carousel export/preview/quality chain and agent-review evidence
- PR #45: closed as superseded because the DM Drafts UI and local composer are already present on current main; PR #46 is a stale conflicting agent-team core duplicate, while PR #47 remains stacked and requires dependency-aware review
- PRs #52-53: cloud long-video worker and persistent per-page style profiles

## Scoring rules

Do not describe a percentage as verified parity unless every included workflow has:
1. code merged into `main`;
2. passing relevant CI on the merged commit;
3. provider credentials and platform permissions configured where needed;
4. successful end-to-end acceptance using owned/licensed media and authorized accounts;
5. visible human approval, audit and failure handling where publishing is involved.

Until then, any overall percentage is a provisional engineering estimate only. Do not award full credit for open PRs, mocked/sample analytics, unconfigured providers, or untested production publishing.

## Safety and independence

- Use only user-owned, licensed, or otherwise authorized media and accounts.
- Keep publishing approval-first; do not bypass platform permissions or account controls.
- Keep DM/comment sending disabled until permissions, consent, rate limits and moderation controls are reviewed.
- Build original Denza workflows and UI; no copying private prompts, source, proprietary assets, or branding.


## Latest main-branch verification — 31 December 2026

- PR #87 merged to main as `45df615abdf0b41e62c4312a3fc8e252ba1421bc` after all six required feature workflows passed.
- The five-agent/two-judge orchestration now validates provider containers and fail-closes publisher requests that attempt publish/send/autopost or bypass human approval. It remains preparation-only; human approval is mandatory and no publish occurs from this team stage.
- PR #45's dashboard DM Drafts UI and local composer are already present on main; its old divergent PR was closed as superseded rather than merged over newer dashboard work.
- These changes improve safety and integration hygiene, not production acceptance of a new feature group. Real social-account OAuth, live insights, licensed-media and live-stream acceptance remain outstanding.
