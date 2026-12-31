# Denza AI — Zero-Subscription Autonomous Reel Studio

Denza ek **₹0/month subscription-free** AI short-video (Instagram Reels / YouTube Shorts) pipeline hai jo **GitHub Actions ke free cloud computer** par chalta hai. Iske liye aapko PC ya laptop ki zaroorat nahi hai — repo upload aur remote control aapke **phone** se ho sakta hai.

## Kya hota hai end-to-end?
1. **Research (`sources.py`):** Aapke niche ke Google News RSS aur custom RSS feeds se fresh topics uthata hai. Purane URLs/titles ko memory (`data/state.json`) mein rakh kar dobara repeat nahi karta. Feeds fail hon toh evergreen educational angle fallback hota hai.
2. **Script Brain (`scriptwriter.py`):** Free LLM (Gemini API free tier → Groq free tier fallback) se hook, scenes, visual search keywords, caption aur hashtags banata hai. Koi API key na mile toh bhi RSS title/summary par grounded deterministic fallback script banata hai taaki pipeline crash na ho.
3. **QC Controller (`qc.py`):** Publish se pehle script check hota hai — hook length, target duration fit, banned words, fake guarantee/hype claims, purane hook se duplication aur optional LLM critic review. Fail hua script auto-rewrite hota hai; phir bhi fail hua toh **render/upload nahi hota**.
4. **Voice + Subtitles (`tts.py`):** Edge-TTS se free neural voiceover aur word-level timing boundaries se synced `.ass` captions (top headline banner + bottom subtitles + brand watermark).
5. **Video Render (`visuals.py` + `render.py`):** Pexels API key ho toh real vertical stock footage, warna source images (`og:image`) ya clean motion-graphic brand cards + slow zoom effect. FFmpeg concat + ASS subtitles burn + `loudnorm` audio normalization.
6. **Delivery & Remote (`telegram.py`, `pipeline.py`, Dashboard):**
   - Telegram par sirf operational text alerts aur dashboard links aate hain. Video delivery Denza Clips Library/review artifacts ke through hoti hai.
   - **Mobile Web Dashboard** (GitHub Pages par `/docs` folder) — Pipeline board, Brain editor, Cloud Run trigger, workflow runs monitor aur instant Approve/Reject buttons.

## Dashboard features
- **Studio:** Status filter chips, search, QC score pills, expandable QC report + script + caption, `<video>` preview modal, MP4 download.
- **Brain:** Niche, language, TTS voice, duration slider, resolution, Approve-first/Full Auto mode, banned-word chips, custom instructions, RSS sources aur YouTube/Instagram toggles edit karke **direct GitHub par `brain.json` commit** karta hai.
- **New Run:** Custom topic ya auto-research se reels generate karne ke liye GitHub `workflow_dispatch` trigger karta hai aur recent runs dikhata hai.
- **Clips Library:** Long video aur authorized live HLS jobs ke liye persistent queue, workflow progress, retry/redispatch, cross-run live resume, MP4 previews, SRT download aur per-clip review. Public GitHub Release source visibility ke liye explicit acknowledgement required hai.
- **Carousel Studio:** Topic + HTTPS source se six-slide 1080×1350 carousel generate karta hai; PNG/manifest ZIP artifact, per-slide Approve/Reject metadata aur no-auto-publish review flow.- **Carousel Studio:** Topic + HTTPS source aur required verified source summary se six-slide 1080×1350 carousel, multi-page PDF, individual PNGs aur manifest ZIP generate karta hai; source context missing ho toh LLM generation block hota hai; dashboard se PDF/PNG direct download, per-slide Approve/Reject metadata aur no-auto-publish review flow.
- **GitHub Connection:** Apna GitHub Personal Access Token dashboard Settings modal mein daalte ho. Token sirf aapke browser ke `localStorage` mein rehta hai aur sirf `api.github.com` ko bheja jaata hai.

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
| `TELEGRAM_BOT_TOKEN` | Optional (recommended) | Telegram par text-only operational alerts bhejta hai |
| `TELEGRAM_CHAT_ID` | With bot token | Aapka personal chat ID (security filter bhi hai) |
| `PEXELS_API_KEY` | Optional | Real stock background video clips |
| `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, `YOUTUBE_REFRESH_TOKEN` | For YT auto-post | YouTube Data API resumable upload |
| `IG_ACCESS_TOKEN`, `IG_USER_ID` | For IG auto-post | Instagram Graph API Reels container + publish |
| `DASHBOARD_URL` (Variable) | Optional | Dashboard ka custom domain/Pages URL override |

## Honest limits aur safety (important)
- **Zero cost possible hai, par cloud "unlimited" nahi hota.** Free Gemini/Groq tiers ki daily rate limits aur GitHub Actions fair-use limits hain. Practical zero-cost speed **2–5 quality reels/day** rakho.
- **Platform daily upload limits hamesha rehti hain.** Instagram/YouTube API quotas aur anti-spam rules apply hote hain. Har account par din mein 2–4 original quality posts safe zone hai.
- **YouTube unverified app note:** Naye Google Cloud OAuth projects (audit na kiye hue) ke API se upload ki gayi videos **private** rehti hain jab tak Google app verification/audit clear na kare. Isliye default `youtube_privacy: "private"` rakha hai. Shuru mein Denza Clips Library/review artifact se MP4 download karke manually public upload karna sabse reliable tareeka hai.
- **Repo Public vs Private:** GitHub Pages free tier aur Instagram Graph API ke public `video_url` fetch ke liye public repo/release assets convenient hain, lekin public Release mein upload hua original source video sabko accessible hota hai. Clips Library acknowledgement isi visibility ko clear karta hai; private/personal videos upload mat karo. Private object storage + authenticated worker retrieval abhi future security work hai. GitHub Secrets mein keys encrypted rehti hain — repo mein plain text keys kabhi mat daalo.
- **60-day schedule rule:** 60 din tak repository mein koi activity nahi hoti toh GitHub scheduled workflows pause kar deta hai. Manual run trigger karna ya repo re-enable karna padta hai.
- **Approve-first recommended:** Naye page ko bina review ke full-auto mat rakho. Pehle 1–2 hafte QC scores aur Denza dashboard previews dekhkar tone set karo, phir Auto-post on karo.

## Local run (agar kabhi PC mil jaye)
```bash
pip install -r requirements.txt
# Linux/macOS mein FFmpeg install hona chahiye
PYTHONPATH=src python -m denza.cli run --count 1 --topic "AI video tools update" --force
PYTHONPATH=src python -m denza.cli sync
# Six-slide carousel (source-grounded)
PYTHONPATH=src python -m denza.cli create-carousel --topic "AI tools for creators" --source-url "https://example.com/article" --source-summary "Short factual summary"
# Unit tests
python -m unittest discover -s tests
```
Local run par MP4 `output/<job_id>/reel.mp4` mein save hoti hai aur dashboard ke liye `docs/assets/videos/` mein copy hoti hai.

## Repo structure
- `brain.json` — Denza Brain configuration (rules, memory settings, niche, voice, QC limits)
- `src/denza/` — Research, LLM, scriptwriter, QC, TTS, visuals, renderer, publisher, Telegram, pipeline modules
- `.github/workflows/` — Autopilot cron, Telegram remote listener, instant dashboard control workflows
- `docs/` — GitHub Pages dashboard (`index.html`, `styles.css`, `app.js`), icons, sample reel
- `scripts/github_uploader.py` — Zero-dependency GitHub repo creator/uploader for Android Termux
- `tests/` — Unit tests (`python3 -m unittest discover -s tests`)


The Clips Library now supports in-dashboard MP4 previews from successful worker artifacts, per-clip SRT download, and persistent approve/reject review records under `data/clip-reviews/`. Review decisions do not publish videos.


Long-video exports include optional face-aware 9:16 reframing using OpenCV's bundled Haar detector. If no usable face track is available, Denza falls back to center crop.


Clip exports trim quiet leading and trailing margins from speech-transcript boundaries while preserving caption timing; internal pauses remain intact.


The long-video worker also detects internal audio pauses and removes matching video/audio intervals, then remaps SRT captions to the shortened timeline. If audio detection is unavailable, it preserves the original clip.


Clips Library submissions now create persistent queue records in data/video-jobs/ before dispatch. GitHub Actions maintains queued/running/capturing/processing/completed/failed status, and the dashboard can display pending records even before a worker run appears. Transient HLS capture failures before the first usable segment receive two bounded retries; valid partial segments are retained after disconnects.


### Carousel Studio

The dashboard queues topic-carousel jobs through `.github/workflows/carousel-worker.yml`. The worker verifies the topic and HTTPS source URL against the persistent job record, generates six 1080×1350 PNG slides plus a manifest/ZIP, and uploads a 14-day review artifact. Each slide has a saved Approve/Reject decision under `data/carousel-reviews/`; this is review metadata only and never publishes content. Model output is constrained to source context, with a cautious fallback when an LLM is unavailable or produces incomplete/banned copy.

### Authorized live stream capture

Clips Library supports bounded capture of authorized, publicly reachable HTTPS HLS media playlists. Configure the exact hostname allowlist in the repository Actions variable `DENZA_LIVE_ALLOWED_HOSTS`; capture duration is limited to 15 minutes. DRM-protected, login-protected and master-playlist streams are not supported. Captures enter the same human-review clip pipeline and are never auto-published.


Live HLS captures are split into rolling one-minute MP4 segments. As soon as a newer segment appears, Denza processes the previous closed segment while FFmpeg continues capturing. Each segment is transcribed with the cached Whisper model; candidates are ranked together into one human-review manifest. Processing is sequential and bounded, with no unbounded task queue.


Live worker recovery now supports cross-run processing resume: rerun the **Denza Authorized Live Stream Capture** workflow with the previous run ID in `resume_run_id`. Denza restores the prior 14-day artifact, verifies segment SHA-256 hashes and generated MP4/SRT files, skips valid completed work, and retries incomplete segments without recapturing the stream. A fresh capture leaves `resume_run_id` blank.
