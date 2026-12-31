# Denza feature parity tracker

Last reviewed: 31 December 2026. Denza implements independent equivalents; it does not copy Katran/SoloDac proprietary code, prompts, assets or branding.

See [12-feature implementation and acceptance matrix](FEATURE_PARITY_IMPLEMENTATION.md) for evidence and remaining limitations.

| # | Capability | Current Denza status |
|---|---|---|
| 1 | Niche research, trend discovery and competitor/page baselines | Partial — RSS/news ranking and imported page metrics; no direct competitor scan or insights API |
| 2 | AI short-form Reel generation | Backend implemented; real account acceptance pending |
| 3 | Voiceover-to-video synchronization | Backend workflow implemented; real media acceptance pending |
| 4 | Authorized reference-Reel analysis/recreation | Partial — original structural brief; no copied dialogue/edits |
| 5 | Livestream/VOD ingestion and highlight clips | Partial — cloud worker, allowlisted HLS capture and resume; real-stream acceptance pending |
| 6 | Topic-to-carousel with QC and export | Partial — copy/QC/PNG/ZIP; licensed image sourcing and inline preview pending |
| 7 | Persistent per-page brand/style memory | Partial — isolated profiles; CSV-derived hook/pillar suggestions can be manually approved into the exact matching page profile |
| 8 | AI scripting/planning in each page's voice | Backend implemented via profile overlay and agent pipeline |
| 9 | Semantic highlight detection/ranking | Partial — provider-assisted scoring with heuristic fallback |
| 10 | Unified approval board, calendar and audit trail | Partial — approval board and persistent calendar; no scheduler service yet |
| 11 | Safe Instagram/YouTube publishing and OAuth lifecycle | Partial — existing publishing paths and human gates; Instagram token lifecycle/permissions need acceptance |
| 12 | Per-page analytics and feedback loop | Partial — CSV insights and account-isolated baselines; dashboard approval writes hook/pillar feedback to the exact matching GitHub page profile; live insights API pending |

## Latest implementation note — 31 December 2026

- Added page-scoped feedback evidence validation: explicit human approval, matching page identity, supported platform, minimum sample count, finite above-baseline uplift and bounded preference values.
- Connected positive CSV-derived hook/pillar suggestions to a dashboard approval action. The action requires the selected Page Profile ID to exactly match the CSV account ID and writes only to that page's GitHub style profile.
- Added regression coverage for invalid evidence and page isolation, plus integration assertions for the dashboard-to-GitHub path.
- Latest branch head `93d993d4de1d4ff51316729255f4939eaeeabf6e`: Per-page profiles CI and Cloud video worker CI passed; Denza parity, Katran parity, Long video, Authorized live worker and Android APK checks were still running at last verification. Do not treat those as passed until GitHub reports success.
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

- Added a five-minute GitHub Actions calendar monitor that scans persisted calendar entries.
- Due entries move idempotently from `scheduled` to `due_for_review` only when `human_approved` is explicitly true.
- Added the `calendar-review-due` CLI command and regression tests for due detection, idempotency and the approval gate.
- The monitor does not publish, upload or send content. A person must still review and perform the final publishing action.
- Scheduled GitHub Actions cron execution starts only after this workflow is present on the repository default branch; the current work remains in the open feature PR until merged.
