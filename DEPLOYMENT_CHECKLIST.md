# Denza AI — Deployment checklist

This package is code-ready, but it is **not live until the repository, secrets, and external services are configured**.

## 1. Upload the project

- Upload the *contents* of this project folder to the root of the GitHub repository.
- Keep the hidden `.github/workflows/` directory; it contains the three automation workflows.
- Do not upload `.env`, API tokens, bot tokens, or any other credentials.
- The included `scripts/github_uploader.py` can upload the full folder, including hidden workflows, from Termux.

## 2. Configure GitHub Actions

In **Repository → Settings → Secrets and variables → Actions**, add the following repository secrets:

| Secret | Needed for |
|---|---|
| `GEMINI_API_KEY` | AI script generation (recommended) |
| `TELEGRAM_BOT_TOKEN` | Telegram delivery and remote commands |
| `TELEGRAM_CHAT_ID` | Destination Telegram chat; use the numeric ID |
| `GROQ_API_KEY` | Optional backup AI provider |
| `PEXELS_API_KEY` | Optional stock footage |
| `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, `YOUTUBE_REFRESH_TOKEN` | Optional YouTube publishing |
| `IG_ACCESS_TOKEN`, `IG_USER_ID` | Optional Instagram publishing |

Optional repository variable: `GEMINI_MODEL` (default is selected by the application). `DASHBOARD_URL` can be set as a repository variable if the Pages URL differs from the default.

**Never paste secrets into chat, source files, screenshots, or commit messages.** Create and store them directly in GitHub's secret form. The app defaults to approve-first; keep that mode until outputs have been reviewed.

## 3. Enable the dashboard

- Open **Settings → Pages**.
- Select **Deploy from a branch**, branch `main`, folder `/docs`, then Save.
- Wait for the Pages deployment workflow to finish. The expected URL is `https://<github-username>.github.io/<repository-name>/`.

## 4. Run a safe first test

- Open **Actions** and enable workflows if GitHub asks.
- Run **Denza Autopilot** manually with count `1` and mode `approve`.
- Confirm the run is green, the queue/dashboard updates, and (if Telegram secrets are configured) a preview arrives in Telegram.
- Test Approve/Reject from the dashboard only after its GitHub connection has been configured in the browser.
- Do not enable social auto-posting until each platform integration has been separately configured and tested. YouTube defaults to private.

## What cannot be completed inside this ZIP

The following require access to accounts owned by the repository owner and cannot be safely fabricated in source code: GitHub upload and Actions activation, API keys, Telegram bot creation/chat authorization, GitHub Pages activation, and live API/platform verification.
