# Carousel image export

`denza.carousel_renderer.render_carousel` converts an original, approval-required text carousel draft into individual PNG slides and a ZIP archive.

- Default export is 1080 × 1350 pixels.
- Three built-in themes are available: midnight, paper and mint.
- Text is wrapped and sized to fit the slide layout.
- Each slide includes a page number and brand label.
- The renderer uses only original text and built-in shapes; it does not fetch external images or publish content.

The returned files are local draft assets. A user must review them before any separate, explicitly approved publishing workflow. The renderer is not yet wired into the mobile dashboard.
