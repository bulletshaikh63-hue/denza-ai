# Per-page style profiles

Denza supports persistent page-specific style settings independently of the legacy root `brain.json`.

## Storage
Each profile is stored at `data/pages/<page_id>/style.json`. Page IDs are limited to 1–80 ASCII letters, digits, underscores and hyphens. Profile writes are atomic through the shared JSON utility. Profiles are not credentials and must not contain access tokens.

## Profile fields
Profiles can override brand name, language, niche, target duration, brand voice, target audience, content pillars, banned words, caption style/footer, aspect ratio, cut pacing, caption font/color/size/position. Validation bounds text/list lengths and duration, and restricts renderer style values to supported options.

## Backward compatibility
When no page ID is supplied, generation continues to use the existing root `brain.json` unchanged. With a page ID, Denza overlays that page's validated profile on a copy of the legacy brain. The shared brain file is never modified by the overlay. Existing pages without a saved profile receive validated defaults.

## CLI
Use `denza run --page-id <page_id>` to generate with a page profile. Profile authoring and dashboard controls are being added as the next integration step; until then, profiles can be created by the Python API `save_page_profile(root, page_id, profile)`.

## Safety
A style profile only affects draft generation/render preferences. It does not grant publishing permissions or bypass existing approval gates.


## Dashboard editor and renderer

The Brain dashboard lists page IDs under `data/pages/`, loads each `style.json`, and saves edits through the connected GitHub Contents API. The Run screen passes the selected page ID through workflow dispatch and the CLI into generation. Page-specific renderer settings control output framing, still-image motion pace, and subtitle font, size, color, placement, and footer. The shared root `brain.json` remains unchanged.
