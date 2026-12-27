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


## Cut-style behavior

The recording clip workflow now accepts the selected `cut_style` and maps it to bounded candidate windows:

- `tight`: 10–35 seconds
- `balanced`: 15–60 seconds
- `relaxed`: 25–90 seconds

The value is validated before transcription/ranking and invalid styles fail closed. A host must pass the selected page's style into `create_recording_clip_drafts`; the dashboard still needs to load and pass the selected page brain. These windows guide candidate selection only and do not change any source media.
