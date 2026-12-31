# Per-page analytics feedback

Denza can calculate page-scoped feedback signals from user-imported official Instagram or YouTube insights CSV exports.

## Required CSV columns
`account_id,content_id,platform,posted_at,views`

## Optional feedback columns
- `content_pillar`: e.g. tutorial, news, creator tips.
- `hook_type`: e.g. question, problem-first, demo.
- `caption_length` and `duration_sec`: numeric metadata for later comparisons.
- `reach,impressions,likes,comments,shares,saves`: platform-exported metrics.

## How feedback works
- Baselines are isolated by account/page and platform.
- A pillar or hook signal is shown only after at least three samples for that label.
- Median views are compared with the page/platform median.
- Suggestions are evidence signals, not causal claims. They do not automatically rewrite a page's style profile or publish content.
- Imported CSV metrics remain local to the browser dashboard; no live platform insights API is claimed.

For stronger conclusions, export consistent time windows and comparable content types. Small or incomplete samples should be treated as exploratory.
