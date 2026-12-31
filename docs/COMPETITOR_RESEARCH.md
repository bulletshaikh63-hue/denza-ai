# Competitor and niche research

Denza's research workflow combines Google News RSS topic discovery with optional public YouTube competitor baselines.

## Official competitor metrics

- Supply up to 10 public YouTube channel IDs in the dashboard's Research view.
- Add a repository Actions secret named `YOUTUBE_API_KEY` with a Google API key enabled for YouTube Data API v3.
- Run the manual **Denza Niche Research** workflow.
- The report includes public channel title, subscriber count (when visible), total views, video count, recent public video sample, and median views/likes/comments. A baseline is marked ready only when at least three videos are returned.
- Each sampled video is flagged as above-usual when its views are at least 1.5× the channel's recent-video median. The report includes the multiplier so the signal is explainable.
- API quota, deleted/private videos, hidden statistics and unavailable channel data can limit results. Missing public metrics are not fabricated.

Denza does not scrape private accounts, bypass platform controls, or infer reach from likes. A YouTube baseline is not an Instagram baseline and is not a promise of future performance. The 1.5× threshold is a configurable product heuristic, not a platform-defined benchmark.

## Research score

Topic scores remain an explainable heuristic based on niche-term relevance, publication recency and title signal. They are not predicted views or virality.

## Output

The workflow uploads `output/research/latest.json` as a 14-day GitHub Actions artifact. The artifact is a research report for human review; it does not publish content.
