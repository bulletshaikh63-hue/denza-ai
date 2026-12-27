# Carousel quality gate

`denza.carousel_qc.evaluate_carousel_draft` checks body readability, repeated slide copy, configured banned words and exaggerated guarantee language before export.

A passing result is still an approval-required draft and is never marked publishable. A manual factual review remains required; this lightweight checker does not verify claims against sources or replace a human review.


The carousel CLI runs this quality gate before rendering. A failed result is printed with its checks and the export is blocked; it does not create PNGs or a ZIP. A passing result still requires manual factual review and remains approval-required.
