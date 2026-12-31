import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from denza.schedule import (
    ScheduleError,
    add_calendar_entry,
    load_calendar,
    move_due_entries_to_review,
    validate_entry,
)
from denza.util import save_json


class ScheduleTests(unittest.TestCase):
    def entry(self, **extra):
        return {
            "id": "slot_1",
            "page_id": "page_a",
            "content_id": "reel_1",
            "platform": "instagram",
            "scheduled_at": "2027-01-02T18:30:00+05:30",
            "status": "draft",
            "human_approved": False,
            **extra,
        }

    def test_add_and_load_calendar_entry(self):
        with tempfile.TemporaryDirectory() as tmp:
            saved = add_calendar_entry(tmp, self.entry())
            self.assertEqual(saved[0]["id"], "slot_1")
            self.assertEqual(load_calendar(tmp)[0]["status"], "draft")

    def test_scheduling_requires_human_approval(self):
        with self.assertRaisesRegex(ScheduleError, "Human approval"):
            validate_entry(self.entry(status="scheduled"))

    def test_review_ready_state_requires_human_approval(self):
        with self.assertRaisesRegex(ScheduleError, "Human approval"):
            validate_entry(self.entry(status="due_for_review", human_approved=False))

    def test_rejects_naive_datetime(self):
        with self.assertRaisesRegex(ScheduleError, "timezone"):
            validate_entry(self.entry(scheduled_at="2027-01-02T18:30:00"))

    def test_due_approved_entry_moves_to_review_once_and_preserves_audit(self):
        with tempfile.TemporaryDirectory() as tmp:
            entry = self.entry(
                scheduled_at="2027-01-02T18:30:00+00:00",
                status="scheduled",
                human_approved=True,
            )
            add_calendar_entry(tmp, entry)
            path = Path(tmp) / "data" / "calendar.json"
            save_json(path, {
                "entries": [entry],
                "audit": [{"action": "created", "entry_id": "slot_1"}],
            })
            now = datetime(2027, 1, 2, 19, 0, tzinfo=timezone.utc)
            ready = move_due_entries_to_review(tmp, now)
            self.assertEqual([item["id"] for item in ready], ["slot_1"])
            self.assertEqual(load_calendar(tmp)[0]["status"], "due_for_review")
            persisted = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(
                [event["action"] for event in persisted["audit"]],
                ["created", "due_for_review"],
            )
            self.assertEqual(move_due_entries_to_review(tmp, now), [])

    def test_due_unapproved_entry_is_not_promoted(self):
        with tempfile.TemporaryDirectory() as tmp:
            entry = self.entry(
                scheduled_at="2027-01-02T18:30:00+00:00",
                status="draft",
                human_approved=False,
            )
            add_calendar_entry(tmp, entry)
            now = datetime(2027, 1, 2, 19, 0, tzinfo=timezone.utc)
            self.assertEqual(move_due_entries_to_review(tmp, now), [])
            self.assertEqual(load_calendar(tmp)[0]["status"], "draft")


if __name__ == "__main__":
    unittest.main()
