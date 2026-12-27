# Rendering with per-page style settings

The renderer now resolves `page_id` to `pages/<page_id>/brain.json` and applies the selected page's output aspect ratio and subtitle font, color, size and position. Inline style values are validated using the same page-brain schema. If no page ID or inline style is supplied, the legacy renderer behavior is preserved.

The page-specific `cut_style` and `music_volume_percent` values are stored and validated but are not yet consumed by the current edit-selection or audio-mix pipeline. The dashboard does not yet provide a page selector or style editor. Do not claim complete end-to-end style parity until those controls and render behaviors are integrated and tested.
