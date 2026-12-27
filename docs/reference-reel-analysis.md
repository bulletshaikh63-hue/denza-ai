# Authorized reference-reel analysis

`denza.reference_analysis.analyze_reference_reel` accepts metadata and optional transcript excerpts supplied by the account owner. An injected provider returns a structural analysis and a new creative brief.

## Guardrails

- Literal `authorized=True` is required.
- The module does not fetch URLs, access private feeds, download media, or capture streams.
- Output focuses on topic, hook category, pacing, structure and format.
- Verbatim reuse of source sentences is rejected; the generated brief must be original.
- Results remain `approval_required` and require editorial review.

This is metadata/transcript analysis, not automated frame-by-frame video understanding. A host integration must separately implement any permitted media upload and processing, account authentication, and user interface.
