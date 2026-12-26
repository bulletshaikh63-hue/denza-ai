"""Fail-closed approval-learning autopilot policy.

Instagram automation is opt-in and unlocks only after ten successful,
recorded human approvals. YouTube always remains per-post approval-gated.
This module decides eligibility only; it does not schedule or publish.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Mapping

LEARNING_APPROVALS_REQUIRED = 10


def _valid_timestamp(value: Any) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
        return True
    except ValueError:
        return False


def successful_approval_count(queue: list[dict]) -> int:
    """Count distinct jobs explicitly approved by a human and QC-passed."""
    seen: set[str] = set()
    for job in queue if isinstance(queue, list) else []:
        if not isinstance(job, Mapping):
            continue
        job_id = job.get("id")
        qc = job.get("qc")
        if (
            isinstance(job_id, str) and job_id.strip()
            and job_id not in seen
            and job.get("approved_by") == "explicit_user_action"
            and _valid_timestamp(job.get("approved_at"))
            and isinstance(qc, Mapping) and qc.get("passed") is True
            and job.get("status") in ("approved", "posted")
        ):
            seen.add(job_id)
    return len(seen)


def instagram_autopilot_eligible(
    job: Mapping[str, Any], brain: Mapping[str, Any], queue: list[dict],
    *, now: datetime | None = None,
) -> tuple[bool, str]:
    """Return whether an Instagram job may publish without per-post approval."""
    if brain.get("autopilot_enabled") is not True:
        return False, "Autopilot is not explicitly enabled."
    if brain.get("paused") is True:
        return False, "Autopilot is paused."
    if brain.get("mode") != "auto" or brain.get("auto_post_instagram") is not True:
        return False, "Instagram auto-post is not enabled."
    if successful_approval_count(queue) < LEARNING_APPROVALS_REQUIRED:
        return False, "Ten successful human approvals are required before autopilot."
    if job.get("status") not in ("approved", "scheduled"):
        return False, "Job is not in an eligible approval/schedule state."
    qc = job.get("qc")
    if not isinstance(qc, Mapping) or qc.get("passed") is not True:
        return False, "QC must pass before autopilot publishing."
    scheduled_at = job.get("scheduled_at")
    if scheduled_at:
        if not _valid_timestamp(scheduled_at):
            return False, "Scheduled timestamp is invalid."
        due = datetime.fromisoformat(scheduled_at.replace("Z", "+00:00"))
        current = now or datetime.now(timezone.utc)
        if due.tzinfo is None:
            due = due.replace(tzinfo=timezone.utc)
        if current.tzinfo is None:
            current = current.replace(tzinfo=timezone.utc)
        if due > current:
            return False, "Scheduled time has not arrived."
    return True, "Instagram autopilot eligibility checks passed."


def youtube_requires_manual_approval() -> bool:
    """YouTube uploads remain explicitly approved per post."""
    return True
