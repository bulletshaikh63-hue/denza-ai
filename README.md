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

## Dashboard features
- **Studio:** Status filter chips, search, QC score pills, expandable QC report + script + caption, `<video>` preview modal, MP4 download.
- **Brain:** Niche, language, TTS voice, duration slider, resolution, Approve-first/Full Auto mode, banned-word chips, custom instructions, RSS sources aur YouTube/Instagram toggles edit karke **direct GitHub par `brain.json` commit** karta hai.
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
- **Denza Autopilot:** Roz 2 baar (`17 3,13 * * *` UTC ≈ 08:47 IST aur 18:47 IST — off-peak minute rakha hai taaki GitHub top-of-hour congestion delay kam ho). Cron badalna ho toh `.github/workflows/autopilot.yml` edit karo.
- **Denza Telegram Remote:** Har 10 minute (`3-53/10 * * * *`) pending Telegram text commands (`/status`, `/generate`, `/niche`, `/lang`, `/mode`, `/pause`, `/resume`) aur callback buttons process karta hai. Dashboard ke buttons `repository_dispatch` se instant workflow trigger karte hain (queue available hone par ~1–3 min).
- **Denza Instant Control:** Dashboard Approve/Reject/Regenerate aur Telegram external dispatch events handle karta hai.

## Secrets reference
| Secret / Variable | Required | Kya karta hai |
|---|---|---|
| `GEMINI_API_KEY` | Recommended (ya Groq) | Script, rewrite aur QC critic (free tier) |
| `GEMINI_MODEL` (Variable) | Optional | Default `gemini-2.5-flash` with fallback to `gemini-2.0-flash` |
| `GROQ_API_KEY` | Optional | Gemini quota khatam hone par backup LLM |
| `TELEGRAM_BOT_TOKEN` | Optional (recommended) | Telegram par text-only operational alerts bhejta hai (video delivery disabled) |
| `TELEGRAM_CHAT_ID` | With bot token | Aapka personal chat ID (security filter bhi hai) |
| `PEXELS_API_KEY` | Optional | Real stock background video clips |
| `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, `YOUTUBE_REFRESH_TOKEN` | For YT auto-post | YouTube Data API resumable upload |
| `IG_ACCESS_TOKEN`, `IG_USER_ID` | For IG auto-post | Instagram Graph API Reels container + publish |
| `DASHBOARD_URL` (Variable) | Optional | Dashboard ka custom domain/Pages URL override |

## Honest limits aur safety (important)
- **Zero cost possible hai, par cloud "unlimited" nahi hota.** Free Gemini/Groq tiers ki daily rate limits aur GitHub Actions fair-use limits hain. Practical zero-cost speed **2–5 quality reels/day** rakho.
- **Platform daily upload limits hamesha rehti hain.** Instagram/YouTube API quotas aur anti-spam rules apply hote hain. Har account par din mein 2–4 original quality posts safe zone hai.
- **YouTube unverified app note:** Naye Google Cloud OAuth projects (audit na kiye hue) ke API se upload ki gayi videos **private** rehti hain jab tak Google app verification/audit clear na kare. Isliye default `youtube_privacy: "private"` rakha hai. Telegram sirf text notifications deta hai; video DENZA backend/dashboard mein rehti hai.
- **Private video handling:** Generated MP4s stay in a private worker-local vault. Public GitHub Release/Pages video uploads are disabled. GitHub Actions storage is ephemeral, and authenticated dashboard preview/durable storage are not deployed yet. Instagram publishing remains blocked until a secure, access-controlled media-delivery adapter is configured.
- **60-day schedule rule:** 60 din tak repository mein koi activity nahi hoti toh GitHub scheduled workflows pause kar deta hai. Manual run trigger karna ya repo re-enable karna padta hai.
- **Approval required:** Every external publish needs a recorded explicit user approval. Autopilot settings alone cannot bypass the approval gate.

## Authorized clip rendering\n\n`denza.clip_render.render_authorized_clip()` trims an explicitly authorized local source file with FFmpeg, reframes it to vertical MP4 and returns a draft marked `draft_approval_required`. It validates the in/out range, source duration, FFmpeg availability and output duration. It does not upload or publish. Install FFmpeg on the worker and call this from a trusted backend after owner authorization.\n\n## Transcript-guided editing

The backend now has an approval-gated transcript editor: `build_edit_plan` suggests filler-word and long-pause ranges, and `render_transcript_edited_clip` merges overlapping suggestions before passing the cuts to FFmpeg. When cuts are requested, FFprobe checks whether the source has audio; video and audio are trimmed together, optional loudness normalization remains opt-in, and the rendered duration is checked against the expected edited duration. This is a local authorized-file workflow only. It does not yet provide an in-dashboard editor UI, connected transcription provider, semantic filler detection, or automatic publishing. A user must explicitly approve the edit plan before rendering.

## Private media vault

Rendered reels are copied to `private_media/<job_id>/reel.mp4` with restrictive filesystem permissions and an opaque `media_key`. The access helper requires an account authorization callback and rejects path traversal. No public video URL is generated. The dashboard now clearly marks private jobs as unavailable for preview rather than showing a broken or public download link.

**Deployment limitation:** GitHub Actions runner disks are ephemeral. This local vault is not durable across separate workflow runs and is not yet connected to an authenticated HTTP preview/download endpoint. Production requires a persistent private volume or a configured private object-storage adapter plus authenticated API routes and account-level authorization. Until those are deployed, approval/publishing on a later runner cannot retrieve the private file. Do not enable autopublishing expecting cross-run media persistence.

**Persistent mount configuration:** `DENZA_MEDIA_ROOT` now selects the private media directory used by both generation and scheduled-job workers. For durable cross-run media, register a trusted self-hosted GitHub Actions runner with a persistent disk, set repository variable `DENZA_RUNNER` to that runner's label, and set `DENZA_MEDIA_ROOT` to an absolute directory on its mounted private volume. The workflow passes both settings to the autopilot. Leaving `DENZA_RUNNER` unset keeps GitHub-hosted `ubuntu-latest`; its disk remains ephemeral even if `DENZA_MEDIA_ROOT` is set to a local path. Restrict self-hosted runners to this trusted repository and never expose the media directory publicly. An authenticated preview/download API and account-scoped endpoint are still required before dashboard playback or external publishing can be enabled.

## Local run (agar kabhi PC mil jaye)
```bash
pip install -r requirements.txt
# Linux/macOS mein FFmpeg install hona chahiye
PYTHONPATH=src python -m denza.cli run --count 1 --topic "AI video tools update" --force
PYTHONPATH=src python -m denza.cli sync
# Unit tests
python -m unittest discover -s tests
```
Local run par MP4 `output/<job_id>/reel.mp4` mein save hoti hai. GitHub Actions runner ka local disk ephemeral hota hai; durable private media storage aur authenticated dashboard preview abhi configured nahi hain. Public Pages/Release video storage disabled hai.

## Repo structure
- `brain.json` — Denza Brain configuration (rules, memory settings, niche, voice, QC limits)
- `src/denza/` — Research, LLM, scriptwriter, QC, TTS, visuals, renderer, publisher, Telegram, pipeline modules
- `.github/workflows/` — Autopilot cron, Telegram remote listener, instant dashboard control workflows
- `docs/` — GitHub Pages dashboard (`index.html`, `styles.css`, `app.js`), icons, sample reel
- `scripts/github_uploader.py` — Zero-dependency GitHub repo creator/uploader for Android Termux
- `tests/` — Unit tests (`python3 -m unittest discover -s tests`)


### Optional clip audio leveling

The authorized local clip renderer supports opt-in FFmpeg loudness normalization (`normalize_audio=True`, EBU-style `loudnorm` target I=-16 LUFS / TP=-1.5 dBTP / LRA=11). It is disabled by default and remains an approval-only local MP4 draft; it does not publish or upload media. The request flag is reported in render metadata and covered by unit tests.


## DENZA 5-agent + 2-judge orchestration

The provider-neutral orchestration module is `src/denza/agent_team.py`.
It requires five separately injected role callables (Scout, Strategist, Creator,
Editor, Publisher) and two separately injected judge callables (Sentinel and
Oracle). Each judge receives the completed agent outputs independently.

Both judges must return `decision: "approve"` before the result becomes
`ready_for_human_approval`. A `revise` decision returns bounded feedback to
the next complete agent pass (two revision rounds by default); a `reject`
decision blocks the workflow. Agent failures and malformed judge decisions
fail closed. This orchestration module never publishes: an explicit human
approval and the existing publishing gates remain separate requirements.

**Deployment status:** this is orchestration infrastructure and mocked tests,
not proof that seven live AI providers are connected. A deployment must inject
real, independently configured provider callables and credentials. No API keys
are stored in source control. Existing `agent.py` content generation is not
yet wired through this new team orchestrator.


## Approval-learning autopilot and scheduler status

Instagram autopilot policy is opt-in and remains fail-closed: it requires ten
distinct successful, explicitly human-approved QC-passed jobs, autopilot enabled,
Instagram auto-post enabled, mode=auto, an unpaused account and a QC-passed
eligible job. YouTube remains per-post human-approval-only.

The scheduled queue selector is `denza.scheduled_queue.due_scheduled_jobs`.
A trusted persistent deployment may invoke
`denza.pipeline.process_due_scheduled_jobs()` periodically. The function
records a publish-attempt marker before external side effects to reduce duplicate
publishing after worker restarts. It is a worker entry point, **not** a deployed
scheduler/cron service.

**Not production-ready yet:** the current Actions runner's private media storage
is ephemeral; the Instagram publishing adapter still needs a durable,
authenticated HTTPS media URL; real Instagram/YouTube OAuth and live publishing
tests are not verified. Do not enable unattended publishing in this deployment.


## Production pipeline: 5 agents + 2 judges

The dashboard Brain has an explicit **Use 5 Agents + 2 Judges** opt-in. When
enabled, the generation pipeline calls Scout, Strategist, Creator, Editor and
Publisher in sequence, then obtains separate Sentinel and Oracle reviews.
Both judges must approve before the script proceeds to deterministic QC and
rendering. Any missing provider response or judge rejection blocks the job.
The Publisher role creates a delivery plan only; it does not publish. Human
approval remains required unless the separate Instagram autopilot policy is
eligible.

The runtime uses the existing Gemini/Groq structured-output provider chain
(`GEMINI_API_KEY` and/or `GROQ_API_KEY`). The seven calls are separate,
but the current adapter does not guarantee seven distinct model identities;
configure provider/model diversity separately before describing the judges as
independent model vendors. Do not enable the toggle until provider credentials
are configured. The setting is stored in the account Brain JSON.

Instagram autopilot has its own explicit dashboard opt-in, pause switch, QC
gate, daily limit and ten-distinct-successful-human-approval learning gate.
YouTube remains manual-approval-only. A scheduler worker and durable private
media deployment are still required before unattended scheduled publishing can
work; the current GitHub Actions runner does not provide persistent media.


## Premium Android experience

The Android wrapper packages the same mobile-first dashboard from `docs/`.
The interface uses the DENZA command-centre palette: graphite/near-black surfaces,
signal-red highlights, white typography, geometric reactor emblem and restrained
HUD-style glow. External Google Fonts were removed so first paint does not wait
on a third-party font download; the app uses system font stacks for predictable
rendering and lower network overhead. Reduced-motion preferences are respected.

The Android workflow builds a debug APK, verifies its package ID and APK
signature, checks a broad safe size range, and uploads the APK with SHA-256 and
build metadata. APK size is measured, not artificially inflated to hit 30–40 MB.
A larger file is acceptable when real functionality/resources justify it.
Debug APKs are for testing; a distributable signed release still requires a
proper release signing configuration and secure signing secrets. Smoothness
must be confirmed on physical Android devices; CI build success alone is not
a real-device performance certification.


## Authenticated private-media API foundation

`src/denza/media_api.py` provides an embeddable WSGI route for
`GET/HEAD /api/media/<job_id>`. It streams private MP4 data (including single
HTTP byte ranges for browser video seeking), sends no-store/security headers,
returns 401 when the host cannot authenticate a user, and conceals unauthorized
or missing media behind 404 responses.

This is **not a deployed API server** and does not invent an authentication
system. The host must mount the WSGI app and inject trusted `authenticate`
and `authorize` callbacks backed by its real session/OAuth identity and
account-to-job ownership database. Until those callbacks, durable storage and
an HTTPS backend are configured, the static GitHub Pages dashboard cannot
preview private media. Do not expose the vault directly or use a shared
hard-coded token.
