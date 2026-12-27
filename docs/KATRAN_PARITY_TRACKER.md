# Katran feature parity tracker

Last reviewed: 27 December 2026. Status is based on Katran's public website, documentation, Business feature table, terms and privacy policy. Katran itself marks some features as coming soon or pilot-only; Denza must not claim those as live until independently implemented and verified.

| Katran capability | Katran public status | Denza status in this integration |
|---|---|---|
| Niche research and trend discovery, including competitor pages and above-usual views | Publicly described as included | Partial: RSS/news topic selection exists; competitor baselines, page scans and above-usual view detection are not complete |
| Six helpers: Kestrel, Quill, Snip, Chief, Pilot, Ping | Six roles described | Partial: five production roles + two judges; Ping/DM backend automation remains missing |
| Research → plan → script in the user's voice | Publicly demonstrated | Partial: topic research and script generation exist; persistent per-page learned voice needs completion |
| Auto edit own footage: remove silences/fillers, vertical/square framing, captions, loudness, hook title | Business table says works today | Partial: existing reel renderer/TTS/captions; upload-first auto-edit/transcription timeline still needs completion |
| Batch upload up to 20 videos and choose page later | Business table says works today | Missing |
| Long video to short clips with captions | Business table says works today | Missing |
| Voiceover to edited long-form YouTube video | SoloDac service page claim | Missing |
| Reference reel in → finished reel out | SoloDac service page claim; creator-copy flow on Katran page marked coming soon | Missing |
| Live stream link → clips while it runs | SoloDac service page claim | Missing |
| Carousel from topic, captions and ZIP download | Publicly demonstrated | Partial: text-to-carousel, QC and PNG/ZIP export in branch; licensed photo sourcing and dashboard preview need completion |
| Per-page style settings: cuts, captions, fonts, colours, positions, aspect, banned words, pronunciations | Business table says works today | Partial: brand Brain settings exist; per-page style profiles and edit-feedback learning need completion |
| Draft board, review and scheduled dates in IST | Business table says works today | Partial: approval queue exists; unified Board columns and persistent schedule calendar need completion |
| Autopilot after 10 consecutive approvals; Instagram only; YouTube always manual | Docs/terms say this is the rule | Missing: do not expose full auto mode as Katran-equivalent until streak gate and platform-specific safeguards exist |
| Instagram OAuth and token lifecycle | Public docs describe Instagram login and disconnect | Partial: current repository has token-based publishing paths; production OAuth lifecycle and secure token storage need completion |
| Auto DM for keyword comments / story replies / inbound messages | Public pages show feature; privacy says not open to every account | Draft only: local composer; webhook, keyword rules, opt-in, permissions and send backend missing |
| Analytics: views, uplift vs usual, best posting time, learn from performance | Publicly shown | Partial: operational queue stats only; social insights ingestion and learning loop missing |
| Always-on cloud worker | Katran product page claim | Partial: scheduled GitHub Actions; not a persistent worker or always-on queue |
| Account privacy, encrypted tokens, disconnect and deletion | Katran privacy policy describes these controls | Needs implementation audit: secure server-side secret handling, deletion workflow and account-scoped isolation |

## Integration rules

1. Do not merge the old diverged feature branch wholesale. Port verified features onto main-based branches.
2. Keep human approval as the default. Add autopilot only after a measured approval-streak gate, platform-specific permissions and pause controls are implemented.
3. Distinguish implemented, partial, coming soon and not implemented in the UI.
4. No fake connected status, demo counts or fabricated analytics in production views.
5. Validate the complete Python suite, JavaScript syntax and Android build for each integration batch.

## Official references

- https://katran.solodac.com/
- https://katran.solodac.com/docs
- https://solodac.com/
- https://katran.solodac.com/terms
- https://katran.solodac.com/privacy