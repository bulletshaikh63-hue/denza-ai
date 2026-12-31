"""Account-scoped social metrics import and above-usual performance signals."""
from __future__ import annotations

import csv
import io
import math
import statistics
from datetime import datetime, timezone
from collections import defaultdict

_NUMERIC = ("views", "reach", "impressions", "likes", "comments", "shares", "saves")


class AnalyticsError(ValueError):
    pass


def _non_negative_integer(value, field: str) -> int:
    """Accept integer values or plain digit strings; reject coercive numeric inputs."""
    if value is None or value == "":
        return 0
    if isinstance(value, bool):
        raise AnalyticsError(field + " must be a non-negative integer.")
    if isinstance(value, int):
        number = value
    elif isinstance(value, str) and value.strip().isascii() and value.strip().isdigit():
        number = int(value.strip())
    else:
        raise AnalyticsError(field + " must be a non-negative integer.")
    if number < 0:
        raise AnalyticsError(field + " must be a non-negative integer.")
    return number


def validate_metric_row(row: dict) -> dict:
    if not isinstance(row, dict):
        raise AnalyticsError("Metric row must be an object.")
    account_value = row.get("account_id")
    content_value = row.get("content_id")
    platform_value = row.get("platform")
    posted_value = row.get("posted_at")
    if not all(isinstance(value, str) for value in (account_value, content_value, platform_value, posted_value)):
        raise AnalyticsError("account_id, content_id, platform and posted_at must be text.")
    account = account_value.strip()
    content = content_value.strip()
    platform = platform_value.strip().lower()
    posted_at = posted_value.strip()
    if not account or len(account) > 120 or not content or len(content) > 160:
        raise AnalyticsError("account_id and content_id are required.")
    if platform not in {"instagram", "youtube"}:
        raise AnalyticsError("platform must be instagram or youtube.")
    if not posted_at or len(posted_at) > 80:
        raise AnalyticsError("posted_at is required.")
    result = {"account_id": account, "content_id": content, "platform": platform, "posted_at": posted_at}
    for key in _NUMERIC:
        result[key] = _non_negative_integer(row.get(key, 0), key)
    for key in ("content_pillar", "hook_type"):
        value = row.get(key, "")
        if value is None:
            value = ""
        if not isinstance(value, str) or len(value) > 120:
            raise AnalyticsError(key + " must be text up to 120 characters.")
        result[key] = value.strip()
    for key in ("caption_length", "duration_sec"):
        result[key] = _non_negative_integer(row.get(key, 0), key)
    return result


def _validate_unique_content_rows(rows: list[dict]) -> list[dict]:
    """Bound direct API inputs and reject duplicate snapshots that inflate baselines."""
    if not isinstance(rows, list) or not rows or len(rows) > 10000:
        raise AnalyticsError("Metric rows must be a list containing 1..10000 rows.")
    seen = set()
    for row in rows:
        identity = (row["account_id"], row["platform"], row["content_id"])
        if identity in seen:
            raise AnalyticsError("Duplicate content_id for the same account and platform.")
        seen.add(identity)
    return rows


def _normalize_metric_rows(rows: list[dict]) -> list[dict]:
    """Validate bounded direct-call input before iterating over it."""
    if not isinstance(rows, list) or not rows or len(rows) > 10000:
        raise AnalyticsError("Metric rows must be a list containing 1..10000 rows.")
    return _validate_unique_content_rows([validate_metric_row(row) for row in rows])


def import_metrics_csv(text: str) -> list[dict]:
    if not isinstance(text, str) or len(text.encode("utf-8")) > 2_000_000:
        raise AnalyticsError("CSV must be text under 2 MB.")
    reader = csv.DictReader(io.StringIO(text))
    fieldnames = reader.fieldnames or []
    if (not fieldnames or len(fieldnames) > 64
            or any(not isinstance(name, str) or not name.strip() for name in fieldnames)
            or len(fieldnames) != len(set(fieldnames))):
        raise AnalyticsError("CSV headers must be non-empty, unique, and limited to 64 columns.")
    required = {"account_id", "content_id", "platform", "posted_at", "views"}
    if not required.issubset(set(fieldnames)):
        raise AnalyticsError("CSV requires account_id, content_id, platform, posted_at and views columns.")
    rows = []
    for row in reader:
        if None in row:
            raise AnalyticsError("CSV row contains unexpected extra columns.")
        if any(value is None for value in row.values()):
            raise AnalyticsError("CSV row is missing one or more column values.")
        rows.append(validate_metric_row(row))
    rows = _validate_unique_content_rows(rows)
    if not rows or len(rows) > 10000:
        raise AnalyticsError("CSV must contain 1..10000 metric rows.")
    return rows



def build_import_provenance(rows: list[dict], imported_at: str | None = None, stale_after_days: int = 30) -> dict:
    """Describe imported-metrics origin, coverage and recency without implying a live API link."""
    normalized = _normalize_metric_rows(rows)
    if not normalized:
        raise AnalyticsError("At least one metric row is required for provenance.")
    if isinstance(stale_after_days, bool) or not isinstance(stale_after_days, int) or not 1 <= stale_after_days <= 365:
        raise AnalyticsError("stale_after_days must be an integer between 1 and 365.")

    if imported_at is None:
        imported = datetime.now(timezone.utc)
    else:
        if not isinstance(imported_at, str) or not imported_at.strip():
            raise AnalyticsError("imported_at must be an ISO-8601 timestamp string.")
        try:
            imported = datetime.fromisoformat(imported_at.strip().replace("Z", "+00:00"))
        except (TypeError, ValueError):
            raise AnalyticsError("imported_at must be an ISO-8601 timestamp.")
        if imported.tzinfo is None:
            imported = imported.replace(tzinfo=timezone.utc)
        imported = imported.astimezone(timezone.utc)
        # A caller-supplied future import time must not make old or invalid
        # platform metrics appear fresh enough to influence content feedback.
        if imported > datetime.now(timezone.utc):
            raise AnalyticsError("imported_at cannot be in the future.")

    parsed_dates = []
    invalid_dates = 0
    for row in normalized:
        try:
            posted = datetime.fromisoformat(row["posted_at"].replace("Z", "+00:00"))
            if posted.tzinfo is None:
                posted = posted.replace(tzinfo=timezone.utc)
            posted = posted.astimezone(timezone.utc)
            if posted > imported:
                invalid_dates += 1
                continue
            parsed_dates.append(posted)
        except (TypeError, ValueError):
            invalid_dates += 1

    latest = max(parsed_dates) if parsed_dates else None
    earliest = min(parsed_dates) if parsed_dates else None
    age_days = int((imported - latest).total_seconds() // 86400) if latest else None
    freshness = "unknown" if age_days is None else ("fresh" if age_days <= stale_after_days else "stale")
    return {
        "source": "user_imported_platform_insights_csv",
        "live_api_connected": False,
        "imported_at": imported.isoformat(),
        "row_count": len(normalized),
        "account_count": len({row["account_id"] for row in normalized}),
        "platform_count": len({row["platform"] for row in normalized}),
        "date_range": {
            "earliest_posted_at": earliest.isoformat() if earliest else None,
            "latest_posted_at": latest.isoformat() if latest else None,
        },
        "parseable_date_count": len(parsed_dates),
        "invalid_or_future_date_count": invalid_dates,
        "latest_post_age_days": age_days,
        "freshness_status": freshness,
        "stale_after_days": stale_after_days,
    }


def summarize_performance(rows: list[dict], min_samples: int = 3, uplift_ratio: float = 1.5) -> dict:
    normalized = _normalize_metric_rows(rows)
    if (isinstance(min_samples, bool) or not isinstance(min_samples, int) or min_samples < 2
            or isinstance(uplift_ratio, bool) or not isinstance(uplift_ratio, (int, float))
            or not math.isfinite(uplift_ratio) or not 1.0 <= uplift_ratio <= 10.0):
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
            "live_api_connected": False, "provenance": build_import_provenance(normalized)}


def derive_feedback_suggestions(rows: list[dict], min_samples: int = 3, imported_at: str | None = None) -> dict:
    """Explain page-scoped content-pillar/hook correlations against other labels only."""
    normalized = _normalize_metric_rows(rows)
    if isinstance(min_samples, bool) or not isinstance(min_samples, int) or not 2 <= min_samples <= 100:
        raise AnalyticsError("min_samples must be an integer between 2 and 100.")
    provenance = build_import_provenance(normalized, imported_at=imported_at)
    approval_data_fresh = provenance["freshness_status"] == "fresh" and provenance["invalid_or_future_date_count"] == 0
    groups = defaultdict(list)
    for row in normalized:
        groups[(row["account_id"], row["platform"])].append(row)
    suggestions = []
    for (account, platform), page_rows in groups.items():
        for dimension in ("content_pillar", "hook_type"):
            buckets = defaultdict(list)
            for row in page_rows:
                label = row.get(dimension, "").strip()
                if label:
                    buckets[label].append(row["views"])
            for label, values in buckets.items():
                # Compare a label only with posts carrying a different label. Including
                # the candidate label in its own baseline can dilute or inflate its signal.
                comparison_values = [
                    row["views"] for row in page_rows
                    if row.get(dimension, "").strip() and row[dimension].strip() != label
                ]
                if len(values) < min_samples or len(comparison_values) < min_samples:
                    continue
                comparison_median = float(statistics.median(comparison_values))
                if comparison_median <= 0:
                    continue
                median = float(statistics.median(values))
                uplift = round(median / comparison_median, 3)
                suggestions.append({
                    "account_id": account, "platform": platform, "dimension": dimension,
                    "value": label, "sample_count": len(values), "median_views": median,
                    "comparison_sample_count": len(comparison_values),
                    "comparison_median_views": comparison_median,
                    "comparison_basis": "other_labeled_posts_same_page_and_platform",
                    "uplift_ratio": uplift,
                    "suggestion": "consider_in_next_draft" if uplift > 1 else "no_positive_signal",
                    "eligible_for_approval": bool(approval_data_fresh and uplift > 1),
                    "approval_block_reason": None if approval_data_fresh else ("invalid_or_future_post_dates" if provenance["invalid_or_future_date_count"] else "stale_or_unknown_metrics_freshness"),
                    "evidence_provenance": {key: provenance[key] for key in ("source", "imported_at", "freshness_status", "invalid_or_future_date_count")},
                    "automatic_profile_change": False,
                })
    suggestions.sort(key=lambda item: item["uplift_ratio"], reverse=True)
    return {"suggestions": suggestions, "source": "user_imported_platform_insights",
            "minimum_samples": min_samples, "automatic_profile_change": False,
            "provenance": provenance}
