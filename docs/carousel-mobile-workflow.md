# Mobile-triggered carousel workflow

The `Denza Carousel Studio` GitHub Actions workflow can be started from the repository's Actions tab using the `workflow_dispatch` inputs:

- Topic
- 3–10 slides
- Hinglish, Hindi or English
- Midnight, paper or mint theme

The workflow uses the configured Gemini-first/Groq-fallback provider, runs the carousel quality gate, and uploads the PNG/ZIP files as a seven-day GitHub Actions artifact. A failed quality gate stops before export. No content is posted to Instagram, YouTube or Telegram.

Required repository secrets: `GEMINI_API_KEY` or `GROQ_API_KEY`. The dashboard does not yet invoke this workflow directly; this is the phone-accessible GitHub Actions path.


## Input boundary

The CLI validates and trims the topic before making any provider request. Topics must be text containing 1–500 characters; invalid or oversized input fails before provider usage. Provider output remains bounded by the carousel draft contract and must pass the quality gate before any PNG/ZIP export.
