# Third-party Components & Licenses — Denza AI

Denza original code is provided for the user's own use. Below are the third-party libraries, tools and services Denza integrates with, and their respective licenses/terms.

- **FFmpeg** (external binary, invoked via subprocess) — licensed under LGPL 2.1+ / GPL v2+ (distribution builds vary). Video rendering and audio loudness normalization.
- **Python libraries (via `requirements.txt`):**
  - `requests` — Apache License 2.0 (HTTP client)
  - `edge-tts` — LGPL-3.0 / MIT (check package metadata; Python wrapper calling Microsoft Edge online read-aloud service). Use within Microsoft's service fair-use terms; suitable for personal/prototype voiceovers. For commercial voiceover at scale, consider a licensed TTS provider.
  - `Pillow` — HPND / MIT-CMU License (image processing and fallback motion cards)
  - `feedparser` — BSD 2-Clause License (RSS/Atom parsing)
- **Fonts rendered in videos:** `DejaVu Sans` (Bitstream Vera / DejaVu font license — permissive, allows embedding and redistribution; installed via `fonts-dejavu-core` on GitHub Ubuntu runners). Noto fonts (`fonts-noto-core`, SIL Open Font License 1.1) installed for broader Unicode coverage.
- **Dashboard fonts (loaded from Google Fonts with display=swap):** Outfit (SIL OFL 1.1), Plus Jakarta Sans (SIL OFL 1.1), JetBrains Mono (SIL OFL 1.1). System sans/mono fallbacks included.
- **Icons:** Hand-authored inline SVG stroke icons for Denza UI (original code).
- **External APIs (user supplies their own free/own keys and agrees to provider ToS):**
  - Google Gemini API (free tier quotas and terms apply)
  - Groq API (free tier quotas and terms apply)
  - Google News RSS feeds (links point to source publishers; verify articles before publishing news summaries)
  - Pexels API (Pexels license — free photos/videos; attribution not required but appreciated)
  - Telegram Bot API (Telegram Bot Platform Terms)
  - YouTube Data API v3 (Google API Terms — unverified projects restricted to private uploads until audit)
  - Meta Instagram Graph API (Meta Platform Terms — Creator/Business account and permissions required)

No API keys, credentials, or proprietary Katran source code are included in this repository. Denza is an independent implementation of an AI content pipeline.
