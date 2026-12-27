# Per-page editing style presets

Each page keeps its own `brain.json` under `pages/<page_id>/`. The validated settings now include:

- Cut style: tight, balanced or relaxed.
- Caption font: sans, serif or mono.
- Caption color: six-digit hex color.
- Caption size and position.
- Output aspect ratio: 9:16, 1:1 or 16:9.
- Music volume percentage.
- Existing language, niche, audience, brand voice, content pillars, banned words and target duration.

Page IDs must be strings containing only letters, numbers, underscores or hyphens. Style values are validated before persistence; each load receives independent defaults so one page cannot mutate another page's settings.

These are configuration primitives. The canonical dashboard/editor and rendering pipeline still need to consume and expose every field before the feature is considered end-to-end complete.
