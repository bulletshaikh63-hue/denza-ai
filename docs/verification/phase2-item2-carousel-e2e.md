# Phase 2 — Item 2: carousel end-to-end integration

## Scope
- #28 approval-gated drafts; #29 analysis briefs; #30 style presets; #31 caption styles.
- #32 PNG/ZIP rendering; #33 Gemini/Groq provider integration; #36 batches of up to five topics.
- #37 carousel copy quality gate; #38 phone/dashboard workflow dispatch; #39 strict topic validation.
- #40 SHA-256 slide and manifest integrity; #41 dashboard workflow dispatch; #42 in-dashboard preview and ZIP download; #43 bounded ZIP parsing.

## Security and workflow order
1. Draft stage calls the configured Gemini/Groq provider, validates the topics and copy, then saves an approval-required JSON artifact. It does not render or publish.
2. Dashboard displays the successful draft run and exposes an explicit **Approve & Render** action.
3. Render stage requires the approval flag and a successful draft artifact from the same workflow and exact source commit. It revalidates the draft and QC before generating PNG/ZIP review outputs.
4. This workflow has no social publishing step. Rendered media remains a review artifact; only user-owned/licensed registered image assets are allowed.

## Verification
- Unit and dashboard regression tests cover provider brief/style/caption wiring, manifest hashing, batch UI, approval stages, fail-closed CLI rendering, preview/download controls and ZIP bounds.
- Initial stale dashboard artifact-listing assertion was updated to the new approval/preview/download actions after the first CI run; rerun the complete suite on the final head.
- Hosted Python, dashboard JavaScript and Android APK checks are required on the final PR head; no production acceptance is inferred from mocked unit tests.
- Live Gemini/Groq and mobile account execution requires the repository owner to configure the provider secrets and connect the dashboard PAT. No credentials are stored in source or chat.
- Production acceptance is pending until a real authorized provider run is approved, rendered, downloaded and verified in the dashboard.
