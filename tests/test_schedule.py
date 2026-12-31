import tempfile
import unittest
from pathlib import Path
from datetime import datetime, timezone
from denza.schedule import ScheduleError, add_calendar_entry, load_calendar, validate_entry, move_due_entries_to_review


class ScheduleTests(unittest.TestCase):
    def entry(self, **extra):
        return {"id":"slot_1","page_id":"page_a","content_id":"reel_1","platform":"instagram","scheduled_at":"2027-01-02T18:30:00+05:30","status":"draft","human_approved":False,**extra}

    def test_add_and_load_calendar_entry(self):
        with tempfile.TemporaryDirectory() as tmp:
            saved = add_calendar_entry(tmp, self.entry())
            self.assertEqual(saved[0]["id"], "slot_1")
            self.assertEqual(load_calendar(tmp)[0]["status"], "draft")

    def test_scheduling_requires_human_approval(self):
        with self.assertRaisesRegex(ScheduleError, "Human approval"):
            validate_entry(self.entry(status="scheduled"))

    def test_rejects_naive_datetime(self):
        with self.assertRaisesRegex(ScheduleError, "timezone"):
            validate_entry(self.entry(scheduled_at="2027-01-02T18:30:00"))


if __name__ == "__main__":
    unittest.main()
