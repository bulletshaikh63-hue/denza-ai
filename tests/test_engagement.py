import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from denza.engagement import draft_comment_reply


class EngagementTests(unittest.TestCase):
    def test_creates_approval_only_reply_draft(self):
        result = draft_comment_reply({"id":"c1","text":"Nice video"}, account_id="a1",
            connected_account_id="a1", permissions={"instagram_manage_comments"},
            proposed_reply="Thanks for watching!")
        self.assertEqual(result["status"], "approval_required")
        self.assertFalse(result["send_enabled"])

    def test_rejects_missing_permission_and_wrong_account(self):
        args = dict(comment={"id":"c1","text":"Hi"}, account_id="a1",
                    connected_account_id="a1", permissions=set(), proposed_reply="Hello")
        with self.assertRaises(PermissionError):
            draft_comment_reply(**args)
        args["permissions"] = {"instagram_manage_comments"}
        args["connected_account_id"] = "a2"
        with self.assertRaises(PermissionError):
            draft_comment_reply(**args)

    def test_rejects_malformed_payloads_and_oversized_fields(self):
        base = dict(account_id="a1", connected_account_id="a1",
                    permissions={"instagram_manage_comments"}, proposed_reply="Hello")
        for comment in (None, {}, {"id":"x" * 201,"text":"ok"}, {"id":"c1","text":"x" * 10001}):
            with self.subTest(comment=comment):
                with self.assertRaises(ValueError):
                    draft_comment_reply(comment, **base)
        with self.assertRaises(ValueError):
            draft_comment_reply({"id":"c1","text":"ok"}, **{**base, "proposed_reply": 123})

    def test_rejects_non_string_account_identity(self):
        with self.assertRaises(PermissionError):
            draft_comment_reply({"id":"c1","text":"ok"}, account_id=None,
                connected_account_id="a1", permissions={"instagram_manage_comments"},
                proposed_reply="Hello")


if __name__ == "__main__":
    unittest.main()
