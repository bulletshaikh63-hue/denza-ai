import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from denza.engagement import draft_comment_reply


class EngagementTests(unittest.TestCase):
    def _args(self, **overrides):
        args = dict(comment={"id": "c1", "text": "Nice video"}, account_id="a1",
                    connected_account_id="a1", permissions={"instagram_manage_comments"},
                    proposed_reply="Thanks for watching!")
        args.update(overrides)
        return args

    def test_creates_approval_only_reply_draft(self):
        result = draft_comment_reply(**self._args())
        self.assertEqual(result["status"], "approval_required")
        self.assertFalse(result["send_enabled"])
        self.assertEqual(result["comment_text"], "Nice video")

    def test_normalizes_unicode_and_preserves_multiline_plain_text(self):
        result = draft_comment_reply(**self._args(
            comment={"id": " c1 ", "text": "Cafe\u0301"},
            proposed_reply="Thanks!\nSee you next time."))
        self.assertEqual(result["comment_text"], "Café")
        self.assertEqual(result["reply_text"], "Thanks!\nSee you next time.")

    def test_rejects_missing_permission_and_wrong_account(self):
        with self.assertRaises(PermissionError):
            draft_comment_reply(**self._args(permissions=set()))
        with self.assertRaises(PermissionError):
            draft_comment_reply(**self._args(connected_account_id="a2"))

    def test_rejects_malformed_payloads_and_oversized_fields(self):
        for comment in (None, {}, {"id": "x" * 201, "text": "ok"},
                        {"id": "c1", "text": "x" * 10001},
                        {"id": 123, "text": "ok"}, {"id": "c1", "text": None}):
            with self.subTest(comment=comment):
                with self.assertRaises(ValueError):
                    draft_comment_reply(**self._args(comment=comment))
        for reply in (123, "", "x" * 2001, "bad\u200btext"):
            with self.subTest(reply=reply):
                with self.assertRaises(ValueError):
                    draft_comment_reply(**self._args(proposed_reply=reply))

    def test_rejects_non_string_account_identity(self):
        with self.assertRaises(PermissionError):
            draft_comment_reply(**self._args(account_id=None))


if __name__ == "__main__":
    unittest.main()
