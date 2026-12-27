# Denza AI — Zero-Subscription Autonomous Reel Studio

Denza ek **₹0/month subscription-free** AI short-video (Instagram Reels / YouTube Shorts) pipeline hai jo **GitHub Actions ke free cloud computer** par chalta hai. Iske liye aapko PC ya laptop ki zaroorat nahi hai — repo upload aur remote control aapke **phone** se ho sakta hai.

## Kya hota hai end-to-end?
1. **Research (`sources.py`):** Aapke niche ke Google News RSS aur custom RSS feeds se fresh topics uthata hai. Purane URLs/titles ko memory (`data/state.json`) mein rakh kar dobara repeat nahi karta. Feeds fail hon toh evergreen educational angle fallback hota hai.
2. **Script Brain (`scriptwriter.py`):** Free LLM (Gemini API free tier → Groq free tier fallback) se hook, scenes, visual search keywords, caption aur hashtags banata hai. Koi API key na mile toh bhi RSS title/summary par grounded deterministic fallback script banata hai taaki pipeline crash na ho.
3. **QC Controller (`qc.py`):** Publish se pehle script check hota hai — hook length, target duration fit, banned words, fake guarantee/hype claims, purane hook se duplication aur optional LLM critic review. Fail hua script auto-rewrite hota hai; phir bhi fail hua toh **render/upload nahi hota**.
4. **Voice + Subtitles (`tts.py`):** Edge-TTS se free neural voiceover aur word-level timing boundaries se synced `.ass` captions (top headline banner + bottom subtitles + brand watermark).
5. **Video Render (`visuals.py` + `render.py`):** Pexels API key ho toh real vertical stock footage, warna source images (`og:image`) ya clean motion-graphic brand cards + slow zoom effect. FFmpeg concat + ASS subtitles burn + `loudnorm` audio normalization.
6. **Delivery & Remote (`telegram.py`, `pipeline.py`, Dashboard):**
   - Telegram par sirf text notification aur dashboard link aata hai; video preview, approval aur download **DENZA Dashboard ke andar** rehte hain.
   - **Mobile Web Dashboard** (GitHub Pages par `/docs` folder) — Pipeline board, Brain editor, Cloud Run trigger, workflow runs monitor aur instant Approve/Reject buttons.

## AI agent team

The optional **Team Mode** runs five specialist stages — Scout, Strategist, Creator, Editor and Publisher — followed by two independent judges, Sentinel (safety/factual integrity) and Oracle (editorial quality). Judge revisions are fed back through a bounded retry loop. A blocked agent or a judge rejection prevents the draft from entering the render queue. Even when both judges approve, the result remains subject to the existing human approval and platform publishing gates. Publisher prepares metadata only; it does not publish. Team mode is opt-in and disabled by default. The job record stores the team status, revision count and judge evidence, and the Studio job detail panel displays each judge's decision and evidence.

## Dashboard features
- **Studio:** Status filter chips, search, QC score pills, expandable QC report + script + caption, video preview modal, MP4 download.
- **Brain:** Niche, language, TTS voice, duration slider, resolution, Approve-first/Full Auto mode, banned-word chips, custom instructions, RSS sources aur YouTube/Instagram toggles edit karke direct GitHub par `brain.json` commit karta hai.
- **New Run:** Custom topic ya auto-research se 1–3 reels generate karne ke liye GitHub `workflow_dispatch` trigger karta hai aur recent workflow runs dikhata hai.
- **GitHub Connection:** Apna GitHub Personal Access Token dashboard Settings modal mein daalte ho. Token sirf current browser session ki memory mein rehta hai; page reload ya tab/session close par dobara connect karna pad sakta hai. Token sirf `api.github.com` ko bheja jaata hai.

## Quick Setup (Phone only)
Saath mein diya gaya **`Denza-Phone-Setup-Guide.pdf`** step-by-step Hinglish guide padho.

Short version:
1. `scripts/github_uploader.py --zip Denza-AI-Complete.zip` chala kar repo aur GitHub Pages automatically set karo (Termux mein sirf Python chahiye, external pip package nahi). Ya manually repo root mein files upload karo (`.github/workflows` folder zaroor saath rahe).
2. GitHub **Settings → Secrets and variables → Actions** mein minimum secrets add karo:
   - `GEMINI_API_KEY` (ya `GROQ_API_KEY`) — free
   - `TELEGRAM_BOT_TOKEN` — @BotFather se
   - `TELEGRAM_CHAT_ID` — @userinfobot se
   - Optional: `PEXELS_API_KEY` (stock videos)
3. GitHub **Actions** tab → Workflows enable karo → **Denza Autopilot** → **Run workflow**.
4. GitHub **Settings → Pages** → Deploy from a branch → `main` / `/docs` → Save. Dashboard 1–3 min mein `https://<username>.github.io/<repo>/` par live hoga.

## Scheduled jobs
- **Denza Autopilot:** Roz 2 baar (`17 3,13 * * *` UTC ≈ 08:47 IST aur 18:47 IST). Cron badalna ho toh `.github/workflows/autopilot.yml` edit karo.
- **Denza Telegram Remote:** Har 10 minute pending Telegram text commands process karta hai. Dashboard buttons `repository_dispatch` se workflow trigger karte hain.
- **Denza Instant Control:** Dashboard Approve/Reject/Regenerate aur Telegram external dispatch events handle karta hai.

## Secrets reference
| Secret / Variable | Required | Kya karta hai |
|---|---|---|
| `GEMINI_API_KEY` | Recommended (ya Groq) | Script, rewrite aur QC critic |
| `GEMINI_MODEL` | Optional | Model selection |
| `GROQ_API_KEY` | Optional | Gemini quota khatam hone par backup LLM |
| `TELEGRAM_BOT_TOKEN` | Optional | Text-only operational alerts |
| `TELEGRAM_CHAT_ID` | With bot token | Personal chat ID |
| `PEXELS_API_KEY` | Optional | Stock background video clips |
| `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, `YOUTUBE_REFRESH_TOKEN` | For YT posting | YouTube API upload |
| `IG_ACCESS_TOKEN`, `IG_USER_ID` | For IG posting | Instagram Graph API |
| `DASHBOARD_URL` | Optional | Dashboard URL override |

## Honest limits aur safety
- Free tiers aur GitHub Actions par rate/fair-use limits hain; zero-cost ka matlab unlimited nahi.
- Platform upload quotas aur anti-spam rules apply hote hain.
- Unverified YouTube OAuth apps ki uploads private reh sakti hain; privacy default ko verify kiye bina public na karein.
- Generated media worker-local ho sakti hai; GitHub Actions storage ephemeral hai. Durable authenticated media delivery abhi production deployment requirement hai.
- Har external publish ke liye recorded explicit user approval required hai. Autopilot settings approval gate bypass nahi kar sakti.
- Sirf apne ya explicitly authorized footage/accounts ka use karein. No private-feed scraping or permission bypass.

## Authorized clip rendering
`denza.clip_render.render_authorized_clip()` trims an explicitly authorized local source file with FFmpeg, reframes it to vertical MP4 and returns a draft marked `draft_approval_required`. It validates the in/out range, source duration, FFmpeg availability and output duration. It does not upload or publish.

## Transcript-guided editing
`denza.edit_plan.build_edit_plan()` produces suggestions for long pauses and configured filler words from transcript timestamps. It accepts only string transcript text and finite numeric timestamps; booleans and numeric strings are rejected rather than coerced. The plan is advisory and does not modify media. `render_transcript_edited_clip` merges overlapping suggestions before FFmpeg rendering, checks source audio when cuts are requested, trims audio/video together and verifies output duration. Explicit user approval is required before rendering. This remains a local authorized-file workflow; in-dashboard editing, live transcription-provider integration and semantic filler detection are not claimed as complete.

## Private media vault
Rendered reels can be stored under an opaque per-job media key with filesystem access checks. Production still requires a durable persistent volume, real authenticated user sessions, account-isolation testing and backup/restore verification. Read `docs/production-readiness-runbook.md` before deployment.

## Instagram DM link drafts (approval-only)
`denza.dm_drafts.draft_dm_link()` validates the selected connected account, the `instagram_manage_messages` permission, recipient/message bounds and credential-free HTTPS links. It creates a reviewable draft only: `send_enabled` is always false and the helper makes no network/API request. Actual messaging delivery, recipient eligibility, platform conversation-window checks and human-approved send integration are not implemented by this helper. Run `python -m unittest discover -s tests -v` to include its regression tests.

### Dashboard DM draft workspace
The dashboard includes a local-only Instagram DM draft composer. It validates message length and HTTPS links, displays a review preview, and offers copy-to-clipboard. It does not verify a connected Instagram account, validate Meta permissions, persist drafts, call Instagram APIs, or send messages. Treat it as a drafting aid only; use the official Meta messaging flow and honor recipient eligibility and messaging-window rules.
