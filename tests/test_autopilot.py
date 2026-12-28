import unittest
from datetime import datetime, timezone, timedelta

from denza.autopilot import (
    LEARNING_APPROVALS_REQUIRED,
    instagram_autopilot_eligible,
    successful_approval_count,
    youtube_requires_manual_approval,
)


def approved_job(job_id):
    return {
        "id": job_id,
        "status": "posted",
        "approved_by": "explicit_user_action",
        "approved_at": "2026-12-26T10:00:00+00:00",
        "qc": {"passed": True},
    }


class AutopilotPolicyTests(unittest.TestCase):
    def setUp(self):
        self.brain = {
            "autopilot_enabled": True,
            "paused": False,
            "mode": "auto",
            "auto_post_instagram": True,
        }
        self.job = {
            "id": "new-job",
            "status": "scheduled",
            "qc": {"passed": True},
        }
        self.queue = [approved_job(str(i)) for i in range(LEARNING_APPROVALS_REQUIRED)]

    def test_ten_successful_approvals_unlock_instagram_eligibility(self):
        ok, _ = instagram_autopilot_eligible(self.job, self.brain, self.queue)
        self.assertTrue(ok)

    def test_nine_approvals_are_not_enough(self):
        ok, reason = instagram_autopilot_eligible(
            self.job, self.brain, self.queue[:-1]
        )
        self.assertFalse(ok)
        self.assertIn("Ten", reason)

    def test_duplicate_approvals_count_once(self):
        queue = self.queue + [dict(self.queue[0])]
        self.assertEqual(successful_approval_count(queue), 10)

    def test_rejection_breaks_the_consecutive_approval_streak(self):
        queue = [{"id": "rejected", "status": "rejected"}] + self.queue
        self.assertEqual(successful_approval_count(queue), 0)

    def test_pending_draft_does_not_break_streak(self):
        queue = [{"id": "pending", "status": "awaiting_approval"}] + self.queue
        self.assertEqual(successful_approval_count(queue), 10)

    def test_pause_switch_blocks(self):
        self.brain["paused"] = True
        ok, _ = instagram_autopilot_eligible(self.job, self.brain, self.queue)
        self.assertFalse(ok)

    def test_explicit_enable_required(self):
        self.brain["autopilot_enabled"] = False
        ok, _ = instagram_autopilot_eligible(self.job, self.brain, self.queue)
        self.assertFalse(ok)

    def test_qc_failure_blocks(self):
        self.job["qc"]["passed"] = False
        ok, _ = instagram_autopilot_eligible(self.job, self.brain, self.queue)
        self.assertFalse(ok)

    def test_future_schedule_waits(self):
        self.job["scheduled_at"] = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
        ok, reason = instagram_autopilot_eligible(self.job, self.brain, self.queue)
        self.assertFalse(ok)
        self.assertIn("not arrived", reason)

    def test_invalid_schedule_fails_closed(self):
        self.job["scheduled_at"] = "tomorrow"
        ok, _ = instagram_autopilot_eligible(self.job, self.brain, self.queue)
        self.assertFalse(ok)

    def test_youtube_always_requires_manual_approval(self):
        self.assertTrue(youtube_requires_manual_approval())


if __name__ == "__main__":
    unittest.main()
