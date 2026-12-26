import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from datetime import datetime, timezone

from denza.scheduled_queue import due_scheduled_jobs


class ScheduledQueueTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 26, 15, 0, tzinfo=timezone.utc)

    def approved(self, **values):
        return {
            "approved_by": "explicit_user_action",
            "approved_at": "2026-12-26T10:00:00+00:00",
            **values,
        }

    def test_returns_only_due_approved_scheduled_jobs_oldest_first(self):
        queue = [
            self.approved(id="later", status="scheduled", scheduled_at="2026-12-26T14:30:00+00:00"),
            self.approved(id="future", status="scheduled", scheduled_at="2026-12-26T16:00:00+00:00"),
            self.approved(id="early", status="scheduled", scheduled_at="2026-12-26T13:00:00+00:00"),
            self.approved(id="draft", status="awaiting_approval", scheduled_at="2026-12-26T12:00:00+00:00"),
        ]
        self.assertEqual([j["id"] for j in due_scheduled_jobs(queue, now=self.now)], ["early", "later"])

    def test_rejects_scheduled_job_without_explicit_human_approval(self):
        queue = [
            {"id": "missing", "status": "scheduled", "scheduled_at": "2026-12-26T13:00:00+00:00"},
            self.approved(id="automated", status="scheduled", approved_by="autopilot",
                          scheduled_at="2026-12-26T13:00:00+00:00"),
            self.approved(id="bad-time", status="scheduled", approved_at="not-a-date",
                          scheduled_at="2026-12-26T13:00:00+00:00"),
        ]
        self.assertEqual(due_scheduled_jobs(queue, now=self.now), [])

    def test_ignores_already_attempted_or_posted(self):
        queue = [
            self.approved(id="attempted", status="scheduled", scheduled_at="2026-12-26T13:00:00+00:00",
                          publish_attempted_at="2026-12-26T13:01:00+00:00"),
            self.approved(id="posted", status="scheduled", scheduled_at="2026-12-26T13:00:00+00:00",
                          posted_at="2026-12-26T13:02:00+00:00"),
        ]
        self.assertEqual(due_scheduled_jobs(queue, now=self.now), [])

    def test_invalid_timestamp_fails_closed(self):
        queue = [self.approved(id="bad", status="scheduled", scheduled_at="tomorrow")]
        self.assertEqual(due_scheduled_jobs(queue, now=self.now), [])

    def test_naive_schedule_is_treated_as_utc(self):
        queue = [self.approved(id="naive", status="scheduled", scheduled_at="2026-12-26T14:00:00")]
        self.assertEqual(len(due_scheduled_jobs(queue, now=self.now)), 1)

    def test_limit_validation_rejects_boolean_and_out_of_range(self):
        for value in (0, 101, True, 1.5):
            with self.subTest(limit=value), self.assertRaises(ValueError):
                due_scheduled_jobs([], now=self.now, limit=value)

    def test_now_must_be_datetime(self):
        with self.assertRaises(ValueError):
            due_scheduled_jobs([], now="2026-12-26T15:00:00Z")


if __name__ == "__main__":
    unittest.main()
