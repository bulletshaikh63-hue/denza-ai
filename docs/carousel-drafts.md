# Denza Carousel Studio

Create original carousel copy and export a set of 1080×1350 PNG slides plus a ZIP and manifest.

The workflow is started from the dashboard and runs on GitHub Actions. Exports are delivered as a workflow artifact. A carousel is a draft: review every claim, source, image right and brand detail before publishing.

## CLI

```bash
python -m denza.cli carousel --topic "Your topic" --slides 6 --language hinglish --theme midnight
```

Languages: `hinglish`, `hindi`, `english`. Themes: `midnight`, `paper`, `mint`. Slide count: 4–10.

The current renderer creates typographic slides and does not fetch licensed stock photos automatically.
