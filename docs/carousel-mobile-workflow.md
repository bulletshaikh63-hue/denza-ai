# Mobile-triggered carousel workflow

The `Denza Carousel Studio` GitHub Actions workflow can be started from the repository's Actions tab using the `workflow_dispatch` inputs:

- Topic
- 3–10 slides
- Hinglish, Hindi or English
- Midnight, paper or mint theme

The workflow uses the configured Gemini-first/Groq-fallback provider, runs the carousel quality gate, and uploads the PNG/ZIP files as a seven-day GitHub Actions artifact. A failed quality gate stops before export. No content is posted to Instagram, YouTube or Telegram.

Required repository secrets: `GEMINI_API_KEY` or `GROQ_API_KEY`. The mobile dashboard now submits workflow_dispatch directly after verifying the workflow is available on the selected branch. It uses the user's existing GitHub connection and requires Actions: write permission. Recent runs are listed in the Carousel tab with links to their run pages and downloadable artifacts.


## Input boundary

The CLI validates and trims the topic before making any provider request. Topics must be text containing 1–500 characters; invalid or oversized input fails before provider usage. Provider output remains bounded by the carousel draft contract and must pass the quality gate before any PNG/ZIP export.


## Dashboard shortcut

The mobile dashboard includes a Carousel tab with topic, slide-count, language and theme inputs. It checks the workflow endpoint before enabling generation, dispatches the workflow through the existing GitHub connection, and lists recent carousel runs. If the workflow is not yet available on the configured branch, generation remains disabled with an explanatory message. The token is not embedded in page markup or committed to the repository; the dashboard reuses the existing connection settings.


## Artifact preview and download

For a successful, non-expired run, the dashboard can request the run's Actions artifact using the connected GitHub token. It reads the ZIP manifest and previews the first PNG slide in-browser, lists slide titles, and offers the original ZIP as a download. The preview parser supports standard stored/deflate ZIP entries in modern browsers; if browser decompression is unavailable, the original ZIP remains the fallback. Artifact downloads require Actions: read permission. Generated content remains a draft and must be fact-checked and approved before use.

## Preview resource limits

The dashboard rejects carousel ZIP archives larger than 50 MB before reading them into memory. Preview parsing is limited to 100 entries, 8 MB per expanded entry and 24 MB total expanded content. Central-directory and local-header offsets are bounds-checked, and deflate output is consumed incrementally with a hard byte cap so malformed or highly compressed archives cannot cause unbounded preview allocation. The original artifact remains available from the GitHub Actions run page when it exceeds preview limits.
