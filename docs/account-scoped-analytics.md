# Account-scoped analytics

`denza.analytics.AnalyticsStore` persists metrics by page, platform, post and timestamp.

- Sources are explicit: `live_api` or `sample`; summaries never combine them.
- Live data is only recorded when a host supplies observations from an authorized platform API.
- Page IDs are isolated in every query.
- Views, reach, likes, comments, shares, saves and clicks are validated as non-negative integers.
- Engagement rate uses reach when present, otherwise views.
- Topic recommendations require a configurable minimum number of posts and are computed only within the requested page/source partition.

This module does not fetch platform analytics, infer connected-account access, or claim that sample data is live. Production still requires the host to wire authenticated provider adapters and obtain the platform's required permissions.
