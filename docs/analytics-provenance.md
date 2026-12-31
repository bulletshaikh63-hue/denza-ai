# Analytics import provenance and freshness

DENZA distinguishes user-imported platform exports from live provider integrations.

## Provenance contract

Python analytics responses expose a `provenance` object with:
- `source`: `user_imported_platform_insights_csv`
- `live_api_connected`: always `false` for CSV imports
- `imported_at`: ISO-8601 timestamp
- `row_count`, `account_count`, and `platform_count`
- earliest and latest parseable post timestamps
- parseable and invalid/future date counts
- age of the latest post and a freshness state

Freshness is `fresh` for a newest parseable post no more than 30 days old, `stale` when older, and `unknown` when no usable date is available. The Python helper permits a bounded threshold from 1 to 365 days.

## Dashboard behavior

The Analytics view labels metrics as user-imported CSV, shows the local import timestamp and post-date window, and explicitly says this is not a live Instagram/YouTube API connection. Existing local imports without a recorded import timestamp are labelled as unavailable; no timestamp or metric is fabricated.

## Privacy and integrity

Imported metrics remain local in browser storage unless the user explicitly approves a feedback suggestion for the matching page profile through the existing GitHub integration. No metrics are automatically published or sent to social accounts.
