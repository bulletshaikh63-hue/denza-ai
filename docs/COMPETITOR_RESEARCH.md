# Competitor and niche research

Denza's research workflow combines Google News RSS topic discovery with optional public YouTube competitor baselines.

## Official competitor metrics

- Supply up to 10 public YouTube channel IDs in the dashboard's Research view.
- Add a repository Actions secret named `YOUTUBE_API_KEY` with a Google API key enabled for YouTube Data API v3.
- Run the manual **Denza Niche Research** workflow.
- The report includes each channel's recent public video sample, median views, median likes and median comments. A baseline is marked ready only when at least three videos are returned.
- API quota, deleted/private videos, hidden statistics and unavailable channel data can limit results. Missing public metrics are not fabricated.

Denza does not scrape private accounts, bypass platform controls, or infer reach from likes. A YouTube baseline is not an Instagram baseline and is not a promise of future performance.

## Research score

Topic scores remain an explainable heuristic based on niche-term relevance, publication recency and title signal. They are not predicted views or virality.

## Output

The workflow uploads `output/research/latest.json` as a 14-day GitHub Actions artifact. The artifact is a research report for human review; it does not publish content.
