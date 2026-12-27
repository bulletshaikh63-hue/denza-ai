import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from denza.dm_drafts import draft_dm_link


class DmDraftTests(unittest.TestCase):
    def kwargs(self, **changes):
        data = dict(account_id="page-1", connected_account_id="page-1",
                    permissions={"instagram_manage_messages"}, recipient_id="user-123",
                    message="Here is the guide", link_url="https://example.com/guide")
        data.update(changes)
        return data

    def test_creates_approval_only_dm_draft(self):
        draft = draft_dm_link(**self.kwargs())
        self.assertEqual(draft["status"], "approval_required")
        self.assertFalse(draft["send_enabled"])

    def test_rejects_wrong_account_or_missing_permission(self):
        with self.assertRaises(PermissionError):
            draft_dm_link(**self.kwargs(connected_account_id="other"))
        with self.assertRaises(PermissionError):
            draft_dm_link(**self.kwargs(permissions=set()))

    def test_rejects_invalid_link_and_oversized_message(self):
        for link in ("http://example.com", "javascript:alert(1)", "https://user:pass@example.com"):
            with self.subTest(link=link), self.assertRaises(ValueError):
                draft_dm_link(**self.kwargs(link_url=link))
        with self.assertRaises(ValueError):
            draft_dm_link(**self.kwargs(message="x" * 2001))


if __name__ == "__main__":
    unittest.main()
