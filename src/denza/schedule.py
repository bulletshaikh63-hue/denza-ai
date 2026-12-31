"""Approval-gated content calendar with explicit timezone-aware schedule records."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
import re

from .util import load_json, save_json


class ScheduleError(ValueError):
    pass


_STATES = {"draft", "approved", "scheduled", "due_for_review", "published", "cancelled"}


def _id(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", value):
        raise ScheduleError("Invalid schedule ID.")
    return value


def validate_entry(entry: dict) -> dict:
    if not isinstance(entry, dict):
        raise ScheduleError("Schedule entry must be an object.")
    item = dict(entry)
    item["id"] = _id(item.get("id"))
    for key in ("page_id", "content_id", "platform"):
        if not isinstance(item.get(key), str) or not item[key].strip() or len(item[key]) > 120:
            raise ScheduleError(key + " is required.")
    if item["platform"] not in {"instagram", "youtube"}:
        raise ScheduleError("Unsupported platform.")
    when = item.get("scheduled_at")
    if not isinstance(when, str):
        raise ScheduleError("scheduled_at must be an ISO datetime.")
    try:
        parsed = datetime.fromisoformat(when.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ScheduleError("scheduled_at must be an ISO datetime.") from exc
    if parsed.tzinfo is None:
        raise ScheduleError("scheduled_at must include a timezone offset.")
    status = item.get("status", "draft")
    if status not in _STATES:
        raise ScheduleError("Invalid schedule status.")
    approved = item.get("human_approved") is True
    if status in {"approved", "scheduled", "due_for_review", "published"} and not approved:
        raise ScheduleError("Human approval is required before scheduling or publishing.")
    item["human_approved"] = approved
    item["status"] = status
    item["scheduled_at"] = parsed.isoformat()
    return item


def calendar_path(root: str | Path) -> Path:
    return Path(root) / "data" / "calendar.json"


def load_calendar(root: str | Path) -> list[dict]:
    data = load_json(calendar_path(root), {"entries": []})
    entries = data.get("entries", []) if isinstance(data, dict) else []
    return [validate_entry(item) for item in entries if isinstance(item, dict)]


def _persist_calendar(root: str | Path, entries: list[dict],
                      audit_events: list[dict] | None = None) -> list[dict]:
    validated = [validate_entry(item) for item in entries]
    if len({item["id"] for item in validated}) != len(validated):
        raise ScheduleError("Schedule IDs must be unique.")
    path = calendar_path(root)
    existing = load_json(path, {"entries": []})
    payload = dict(existing) if isinstance(existing, dict) else {}
    payload["entries"] = validated
    if audit_events:
        audit = payload.get("audit", [])
        if not isinstance(audit, list):
            audit = []
        payload["audit"] = (audit + audit_events)[-500:]
    save_json(path, payload)
    return validated


def save_calendar(root: str | Path, entries: list[dict]) -> list[dict]:
    return _persist_calendar(root, entries)


def add_calendar_entry(root: str | Path, entry: dict) -> list[dict]:
    entries = load_calendar(root)
    item = validate_entry(entry)
    if any(existing["id"] == item["id"] for existing in entries):
        raise ScheduleError("Schedule ID already exists.")
    entries.append(item)
    return save_calendar(root, entries)



def move_due_entries_to_review(root: str | Path, now: datetime | None = None) -> list[dict]:
    """Idempotently surface due, human-approved calendar items for manual review.

    This function never publishes or dispatches content. It only changes a
    scheduled item to due_for_review so the dashboard can show it to a person.
    """
    current = now or datetime.now().astimezone()
    if current.tzinfo is None:
        raise ScheduleError("now must include a timezone.")
    entries = load_calendar(root)
    changed = []
    for item in entries:
        if item["status"] != "scheduled" or item["human_approved"] is not True:
            continue
        due = datetime.fromisoformat(item["scheduled_at"])
        if due <= current:
            item["status"] = "due_for_review"
            item["review_ready_at"] = current.isoformat()
            changed.append(item)
    if changed:
        audit_events = [{
            "action": "due_for_review",
            "entry_id": item["id"],
            "page_id": item["page_id"],
            "platform": item["platform"],
            "timestamp": current.isoformat(),
            "actor": "calendar-monitor",
        } for item in changed]
        _persist_calendar(root, entries, audit_events)
    return changed
