# Per-page style profiles

Denza supports persistent page-specific style settings independently of the legacy root `brain.json`.

## Storage
Each profile is stored at `data/pages/<page_id>/style.json`. Page IDs are limited to 1–80 ASCII letters, digits, underscores and hyphens. Profile writes are atomic through the shared JSON utility. Profiles are not credentials and must not contain access tokens.

## Profile fields
Profiles can override brand name, language, niche, target duration, brand voice, target audience, content pillars, banned words, caption style/footer, aspect ratio, cut pacing, caption font/color/size/position. Validation bounds text/list lengths and duration, and restricts renderer style values to supported options.

## Prompt overlay formatting

Page-specific brand voice, audience, caption guidance and content pillars are appended to the effective generation instructions as separate newline-delimited entries. If the legacy brain has no `custom_instructions` field, the overlay initializes it safely. The operation still works on a copy and does not rewrite the shared `brain.json`.

## Backward compatibility
When no page ID is supplied, generation continues to use the existing root `brain.json` unchanged. With a page ID, Denza overlays that page's validated profile on a copy of the legacy brain. The shared brain file is never modified by the overlay. Existing pages without a saved profile receive validated defaults.

## CLI
Use `denza run --page-id <page_id>` to generate with a page profile. Profiles can be created through the Brain dashboard's Multi-page Style Profiles editor or the Python API `save_page_profile(root, page_id, profile)`.

## Safety
A style profile only affects draft generation/render preferences. It does not grant publishing permissions or bypass existing approval gates.


## Dashboard editor and renderer

The Brain dashboard lists page IDs under `data/pages/`, loads each `style.json`, and saves edits through the connected GitHub Contents API. The Run screen passes the selected page ID through workflow dispatch and the CLI into generation. Page-specific renderer settings control output framing, still-image motion pace, and subtitle font, size, color, placement, and footer. The shared root `brain.json` remains unchanged.

## Automated regression coverage

The Python test suite checks profile persistence, validation, renderer style application, and legacy Brain isolation. `tests/test_page_profile_integration.py` additionally verifies that the CLI forwards a selected page ID, omitted IDs preserve the legacy default, the dashboard saves and dispatches the selected profile, and the Autopilot workflow passes that ID to the CLI. CI also runs `node --check docs/app.js` before the Python unit suite.

## Browser-level regression test

`tests/browser/page_profiles.e2e.cjs` runs the dashboard in headless Chromium with a mocked GitHub API. It exercises the actual page-profile editor to save a new profile, reload the dashboard and restore the saved values, then dispatch a cloud run and assert the selected page ID is included in the workflow inputs. The Python CI workflow installs Playwright/Chromium and runs this test before the Python unit suite. The test validates the browser-to-API contract without using live repository credentials or changing repository data.
