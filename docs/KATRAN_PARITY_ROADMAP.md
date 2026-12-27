# Katran parity roadmap

This is an implementation-gap tracker, not a claim of feature equivalence. Katran's public product and documentation describe niche research, style-aware reel creation, approval-first posting, Instagram autopilot after an approval streak, YouTube Shorts, voiceover-to-video editing, reference-reel workflows, live-stream clipping, carousels, per-page memory and messaging.

## Verified Denza status (27 Dec 2026)

| Capability | Denza status | Evidence / gap |
|---|---|---|
| Niche topic discovery | Partial | RSS/Google News candidate collection and LLM topic selection exist. Competitor-page benchmarking and views-vs-baseline trend discovery are not implemented. |
| Five specialist agents + two judges | In review | PR #48 adds five role-separated calls and two judges with bounded revisions. Roles currently use the configured Gemini/Groq fallback chain, not five independently hosted model providers. |
| Reel scripts and QC | Implemented foundation | Existing script generation/QC pipeline; PR #48 adds optional team review before render. |
| Reel editing and captions | Partial | Existing vertical render/TTS workflow. Full style-matched timeline editing with sourced footage, music and 16:9 voiceover workflow is not verified. |
| Human approval | Implemented foundation | Queue approval workflow exists; team mode in PR #48 forces approval. |
| Instagram autopilot after 10 approvals | Gap | No verified consecutive-approval threshold gate. Existing auto mode must not be represented as equivalent. |
| YouTube Shorts | Partial | Publishing integration exists in the project, but end-to-end account authorization and production verification remain outstanding. |
| Reference reel analysis | Gap | No production-grade source extraction and edit-match pipeline is integrated on main. |
| Live-stream clipping | Gap | No verified continuous live-stream ingestion and clip dispatch workflow on main. |
| Topic-to-carousel | In review | PR #49 adds original slide copy, QC and local PNG/ZIP export. It does not source photos or publish. |
| Per-page style memory | Partial | Existing brand configuration is not yet a verified account-scoped style memory system. |
| DM automation | Draft only | PR #45 adds a local-only composer and copy action. It does not connect to Instagram, verify permissions or send DMs. |
| Performance analytics | Partial | Queue and operational stats exist; competitor benchmarking, post-performance learning and recommended posting-time analysis are not verified. |
| Persistent cloud worker | Gap | Scheduled worker entry points need a persistent hosting/runtime and storage deployment; repository workflows alone do not prove always-on execution. |

## Safe integration order

1. Land and validate PRs #45, #48 and #49 independently; do not merge the old highly-diverged feature branch wholesale.
2. Complete account-scoped identity, permissions and persistent storage before enabling real posting or messaging.
3. Add measured analytics and approval-streak gating before any autopilot claim.
4. Build and test reference-video and live-stream workflows with explicit source, rights and retention controls.
5. Add page-specific style memory and photo-backed carousel design after the content and asset pipeline is verified.

## Public product references

- https://solodac.com/katran
- https://katran.solodac.com/docs
- https://katran.solodac.com/
