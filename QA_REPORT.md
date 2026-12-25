# Denza AI — Local QA Report

## Verified in this environment
- Python source compilation: PASS (`compileall`)
- Unit tests: PASS (7/7)
- CLI startup/help: PASS (`python -m denza.cli --help`)
- Dashboard JavaScript syntax: PASS (`node --check docs/app.js`)
- Service worker JavaScript syntax: PASS (`node --check docs/sw.js`)
- GitHub Actions workflow YAML parsing: PASS (3 workflow files)
- Sample MP4: included in project archive

## Environment notes
- `ffmpeg`, `requests`, and Pillow are available in the audit environment.
- `edge_tts` and `feedparser` are not installed in this audit environment. The GitHub Actions workflows install all entries from `requirements.txt` before running the pipeline, so this is not evidence of a missing project dependency.

## Not verified / requires external setup
- Live GitHub Actions execution and GitHub Pages deployment.
- Gemini/Groq, Telegram, Pexels, YouTube, or Instagram API calls; these require user-owned credentials configured as GitHub Actions secrets.
- End-to-end reel rendering/delivery on GitHub-hosted runner.
- Android APK build/signing. The repository is a Python automation backend plus a web/PWA dashboard; it does not currently contain a native Android Gradle project.

## Safety defaults
- Workflow dispatch defaults to one reel and `approve` mode.
- Keep publishing in approval mode until API credentials and delivery are tested.
