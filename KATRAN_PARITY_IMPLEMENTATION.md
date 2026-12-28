# Katran parity implementation — execution plan

## Source baseline and guardrails
This branch is based on the Android CI branch commit `5aa9236`. The checked-in tree is the legacy 95-entry Telegram-first application, not the newer complete DENZA source archive previously described. This branch is therefore a **parity foundation**, not a declaration that all seven workstreams are integrated into the latest product.

All ingestion must be limited to user-owned or explicitly authorized media/accounts. Never scrape private feeds or bypass platform access controls. All generated clips and posts remain drafts until explicit approval. No video previews or files are delivered through Telegram; the intended destination is the in-app library/dashboard.

## Workstreams and acceptance gates

1. **Semantic clipping**
   - Accept word-timestamped transcripts from authorized uploads/recordings.
   - Generate bounded candidate windows, rank with an injected semantic judge, expose editable in/out points and rationale.
   - If no model provider is configured, label output heuristic; never call it semantic AI.
   - Tests cover invalid timestamps, bounds, ranking, provider outage and empty transcripts.

2. **Reference Reel analysis**
   - Accept a public/authorized URL or user-provided reference metadata.
   - Analyze structure, pacing, topic and format only; generate an original brief, never reproduce protected footage/audio/script.
   - Require provider adapter, URL safety checks and explicit user confirmation before processing.

3. **Advanced own-footage editing**
   - Add transcript-aligned silence/filler suggestions, caption timing, audio-level QC and reusable per-page presets.
   - Keep edits non-destructive; export only after QC and approval.

4. **Live-stream clipping**
   - Support recordings supplied by the account owner or an authorized platform export.
   - Reuse the transcript candidate pipeline; no unauthorized stream capture.

5. **Instagram/YouTube integration**
   - Verify OAuth state, scopes, expiry and refresh handling; account-scoped configuration.
   - Mocked tests must be labeled mocked; live tests require configured credentials and an authorized test account.
   - Publishing stays approval-first and respects platform constraints.

6. **Comment/DM workflows**
   - Read only permitted account data; generate suggested replies/DM link drafts.
   - Sending requires explicit per-action approval and the relevant platform permissions. No unsolicited bulk messaging.

7. **Page brain, trends, carousel and analytics**
   - Isolate style/settings per connected page; track public/authorized trends; generate editable carousels.
   - Analytics must distinguish live API data from sample/demo data and feed only verified metrics into recommendations.

## Definition of done
Each workstream requires code integrated with the canonical DENZA source, automated tests, documented provider configuration, and explicit separation of mocked versus live verification. Android and web must consume the same source. Parity estimates only change after the feature matrix is verified end-to-end.


## 5-agent + 2-judge foundation status

A provider-neutral orchestration module now defines Scout, Strategist, Creator,
Editor and Publisher, followed by independent Sentinel and Oracle reviews.
Judge revisions are bounded (default two rounds); rejection or agent blocking
fails closed. Both approvals only unlock a human approval step, never direct
publishing. Mocked unit tests cover ordering, feedback retries, rejection,
missing providers and retry bounds.

Not yet complete: live provider configuration, wiring this orchestrator into
the production generation pipeline, and end-to-end platform verification.
