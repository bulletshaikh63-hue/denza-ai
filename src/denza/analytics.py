"""Account-scoped social metrics import and above-usual performance signals."""
from __future__ import annotations

import csv
import io
import statistics
from collections import defaultdict

_NUMERIC = ("views", "reach", "impressions", "likes", "comments", "shares", "saves")


class AnalyticsError(ValueError):
    pass


def validate_metric_row(row: dict) -> dict:
    if not isinstance(row, dict):
        raise AnalyticsError("Metric row must be an object.")
    account = str(row.get("account_id") or "").strip()
    content = str(row.get("content_id") or "").strip()
    platform = str(row.get("platform") or "").strip().lower()
    posted_at = str(row.get("posted_at") or "").strip()
    if not account or len(account) > 120 or not content or len(content) > 160:
        raise AnalyticsError("account_id and content_id are required.")
    if platform not in {"instagram", "youtube"}:
        raise AnalyticsError("platform must be instagram or youtube.")
    if not posted_at or len(posted_at) > 80:
        raise AnalyticsError("posted_at is required.")
    result = {"account_id": account, "content_id": content, "platform": platform, "posted_at": posted_at}
    for key in _NUMERIC:
        value = row.get(key, 0)
        if isinstance(value, bool):
            raise AnalyticsError(key + " must be a non-negative integer.")
        try:
            number = int(value or 0)
        except (TypeError, ValueError):
            raise AnalyticsError(key + " must be a non-negative integer.")
        if number < 0 or str(value).strip() not in {"", str(number)} and not isinstance(value, int):
            raise AnalyticsError(key + " must be a non-negative integer.")
        result[key] = number
    for key in ("content_pillar", "hook_type"):
        value = row.get(key, "")
        if value is None:
            value = ""
        if not isinstance(value, str) or len(value) > 120:
            raise AnalyticsError(key + " must be text up to 120 characters.")
        result[key] = value.strip()
    for key in ("caption_length", "duration_sec"):
        value = row.get(key, 0)
        if isinstance(value, bool):
            raise AnalyticsError(key + " must be a non-negative integer.")
        try:
            number = int(value or 0)
        except (TypeError, ValueError):
            raise AnalyticsError(key + " must be a non-negative integer.")
        if number < 0 or str(value).strip() not in {"", str(number)} and not isinstance(value, int):
            raise AnalyticsError(key + " must be a non-negative integer.")
        result[key] = number
    return result


def import_metrics_csv(text: str) -> list[dict]:
    if not isinstance(text, str) or len(text.encode("utf-8")) > 2_000_000:
        raise AnalyticsError("CSV must be text under 2 MB.")
    reader = csv.DictReader(io.StringIO(text))
    required = {"account_id", "content_id", "platform", "posted_at", "views"}
    if not required.issubset(set(reader.fieldnames or [])):
        raise AnalyticsError("CSV requires account_id, content_id, platform, posted_at and views columns.")
    rows = [validate_metric_row(row) for row in reader]
    if not rows or len(rows) > 10000:
        raise AnalyticsError("CSV must contain 1..10000 metric rows.")
    return rows


def summarize_performance(rows: list[dict], min_samples: int = 3, uplift_ratio: float = 1.5) -> dict:
    normalized = [validate_metric_row(row) for row in rows]
    if isinstance(min_samples, bool) or min_samples < 2 or not 1.0 <= uplift_ratio <= 10.0:
        raise AnalyticsError("Invalid baseline settings.")
    groups = defaultdict(list)
    for row in normalized:
        groups[(row["account_id"], row["platform"])].append(row)
    items = []
    baselines = []
    for (account, platform), group in groups.items():
        values = [item["views"] for item in group]
        baseline = float(statistics.median(values))
        baselines.append({"account_id": account, "platform": platform, "sample_count": len(values),
                          "median_views": baseline, "ready": len(values) >= min_samples})
        for item in group:
            above = len(values) >= min_samples and baseline > 0 and item["views"] >= baseline * uplift_ratio
            items.append({**item, "baseline_views": baseline, "above_usual": above,
                          "uplift_ratio": round(item["views"] / baseline, 2) if baseline else None})
    return {"items": items, "baselines": baselines, "minimum_samples": min_samples,
            "above_usual_threshold": uplift_ratio, "source": "user_imported_platform_insights",
            "live_api_connected": False}


def derive_feedback_suggestions(rows: list[dict], min_samples: int = 3) -> dict:
    """Explain page-scoped content-pillar/hook correlations without auto-editing profiles."""
    normalized = [validate_metric_row(row) for row in rows]
    if isinstance(min_samples, bool) or not 2 <= min_samples <= 100:
        raise AnalyticsError("min_samples must be between 2 and 100.")
    groups = defaultdict(list)
    for row in normalized:
        groups[(row["account_id"], row["platform"])].append(row)
    suggestions = []
    for (account, platform), page_rows in groups.items():
        baseline = float(statistics.median([row["views"] for row in page_rows]))
        for dimension in ("content_pillar", "hook_type"):
            buckets = defaultdict(list)
            for row in page_rows:
                label = row.get(dimension, "").strip()
                if label:
                    buckets[label].append(row["views"])
            for label, values in buckets.items():
                if len(values) < min_samples or baseline <= 0:
                    continue
                median = float(statistics.median(values))
                uplift = round(median / baseline, 3)
                suggestions.append({
                    "account_id": account, "platform": platform, "dimension": dimension,
                    "value": label, "sample_count": len(values), "median_views": median,
                    "page_median_views": baseline, "uplift_ratio": uplift,
                    "suggestion": "consider_in_next_draft" if uplift > 1 else "no_positive_signal",
                    "automatic_profile_change": False,
                })
    suggestions.sort(key=lambda item: item["uplift_ratio"], reverse=True)
    return {"suggestions": suggestions, "source": "user_imported_platform_insights",
            "minimum_samples": min_samples, "automatic_profile_change": False}
