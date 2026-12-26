"""Fail-closed approval checks for external publishing."""
from __future__ import annotations

from datetime import datetime


def approval_is_valid(job: dict) -> bool:
    """Require a human approval record and reject already-posted jobs."""
    if not isinstance(job, dict) or job.get("status") not in ("approved", "scheduled"):
        return False
    if not isinstance(job.get("id"), str) or not job["id"].strip():
        return False
    if not isinstance(job.get("approved_by"), str) or job["approved_by"] != "explicit_user_action":
        return False
    stamp = job.get("approved_at")
    if not isinstance(stamp, str) or not stamp.strip():
        return False
    try:
        datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except ValueError:
        return False
    return job.get("status") != "posted"
