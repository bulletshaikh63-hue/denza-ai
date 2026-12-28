import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from denza.approval import approval_is_valid


class ApprovalGateTests(unittest.TestCase):
    def test_accepts_explicit_human_approval(self):
        job = {"id":"job-1", "status":"approved",
               "approved_by":"explicit_user_action",
               "approved_at":"2026-12-26T10:00:00+00:00"}
        self.assertTrue(approval_is_valid(job))

    def test_rejects_missing_or_invalid_approval_metadata(self):
        valid = {"id":"job-1", "status":"approved",
                 "approved_by":"explicit_user_action",
                 "approved_at":"2026-12-26T10:00:00+00:00"}
        cases = [
            {},
            {**valid, "status":"awaiting_approval"},
            {**valid, "approved_by":"autopilot"},
            {**valid, "approved_at":""},
            {**valid, "approved_at":"not-a-date"},
            {**valid, "id":" "},
            {**valid, "status":"posted"},
        ]
        for job in cases:
            with self.subTest(job=job):
                self.assertFalse(approval_is_valid(job))

    def test_rejects_non_object(self):
        for value in (None, [], "approved"):
            self.assertFalse(approval_is_valid(value))


if __name__ == "__main__":
    unittest.main()
