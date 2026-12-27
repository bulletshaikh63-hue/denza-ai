# Approval-gated carousel drafts

`denza.carousel.create_carousel_draft` turns a user-supplied topic into an editable text carousel draft through an injected content generator.

## Contract

- The topic is bounded to 500 characters.
- The slide count is an integer from 3 to 10.
- Each slide requires a title (1–80 characters) and body (1–400 characters); an optional visual hint is limited to 200 characters.
- Provider output must contain exactly the requested number of slides and distinct titles.
- Invalid or unavailable provider output fails closed; no copy is fabricated and no publishing is attempted.
- Every result remains in `approval_required` state.

The generator adapter is supplied by the host application. This module does not itself configure an LLM, retrieve reference content, render images, or publish. Provider-backed output still requires editorial review before use.


## CLI usage

Generate original slide copy and export PNGs plus a ZIP locally:

```bash
PYTHONPATH=src python -m denza.cli carousel --topic "Science basics" --slides 6 --language hinglish --theme midnight --output output/carousels
```

The command uses the configured Gemini provider with Groq fallback. It fails closed when no valid provider response is available. It does not post or send the generated files.
