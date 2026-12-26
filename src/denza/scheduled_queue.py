"""Deterministic, timezone-aware due-job selection for the scheduler worker.

This module does not run a background worker. A deployment scheduler must call
these helpers and persist the returned queue changes.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Mapping

from .approval import approval_is_valid


def _parse_time(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed
    except ValueError:
        return None


def due_scheduled_jobs(
    queue: list[dict], *, now: datetime | None = None, limit: int = 10
) -> list[dict]:
    """Return due jobs only when a valid explicit human approval is present.

    Selection is deterministic and read-only. It does not claim a job, publish
    it, or provide cross-worker locking; the persistence layer must do that.
    """
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
        raise ValueError("limit must be an integer from 1 to 100")
    if now is not None and not isinstance(now, datetime):
        raise ValueError("now must be a datetime")
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    due: list[tuple[datetime, dict]] = []
    for job in queue if isinstance(queue, list) else []:
        if not isinstance(job, Mapping) or job.get("status") != "scheduled":
            continue
        if not approval_is_valid(dict(job)):
            continue
        if job.get("publish_attempted_at") or job.get("posted_at"):
            continue
        scheduled = _parse_time(job.get("scheduled_at"))
        if scheduled is not None and scheduled <= current:
            due.append((scheduled, dict(job)))
    due.sort(key=lambda item: (item[0], str(item[1].get("id", ""))))
    return [job for _, job in due[:limit]]
