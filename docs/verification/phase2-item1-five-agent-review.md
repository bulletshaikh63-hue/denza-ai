# Phase 2 — Item 1: five-agent / two-judge review

- Branch: `feature/item1-five-agent-review-integration`; source PRs #44, #46 and #47 audited as dependencies.
- Main already had five agent roles, two judges, Gemini/Groq runtime adapters, and team-mode orchestration.
- Gap: structured judge evidence was not retained on failures, and the prior team path rendered/uploaded before human approval.
- Fix: evidence-bearing fail-closed review errors persist in job JSON. Team-mode success creates a script-only `awaiting_approval` job; Telegram sends Approve & Render / Reject actions. Render is invoked only after the human approve callback. Public Release upload is not used in this path.
- Acceptance: tests cover five agent calls + two judge calls, no render/publish/upload before approval, render only after approval, and rejection blocking render/publish.
- Hosted CI: rerun required on latest PR head; earlier attempt exposed and fixed rejection-path ordering. APK rebuild required for the latest code head. Production account/API acceptance remains pending.
