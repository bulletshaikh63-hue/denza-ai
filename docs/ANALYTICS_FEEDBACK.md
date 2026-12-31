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
- Suggestions are evidence signals, not causal claims. Positive signals with at least three samples can be manually approved from the dashboard when the selected Page Profile ID exactly matches the CSV account_id.
- Approval writes the suggested content pillar or hook into that page's GitHub style profile. Preferred hooks and content pillars are kept page-scoped; no content is published by this action.
- The dashboard requires a verified GitHub connection and records the change as a repository commit. It does not silently approve or learn from another page's metrics.
- Imported CSV metrics remain local to the browser dashboard; no live platform insights API is claimed.

For stronger conclusions, export consistent time windows and comparable content types. Small or incomplete samples should be treated as exploratory.
