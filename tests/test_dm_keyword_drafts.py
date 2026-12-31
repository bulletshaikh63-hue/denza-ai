import unittest
from denza.dm_keyword_drafts import draft_keyword_replies

class DmKeywordDraftTests(unittest.TestCase):
    def base(self):
        return {
            "comments": [
                {"comment_id": "c1", "recipient_id": "u1", "text": "Please send GUIDE"},
                {"comment_id": "c2", "recipient_id": "u2", "text": "I want the checklist"},
                {"comment_id": "c1", "recipient_id": "u1", "text": "duplicate comment"},
                {"comment_id": "c3", "recipient_id": "u3", "text": "Nice post"},
            ],
            "keyword_links": {"guide": "https://example.com/guide", "checklist": "https://example.com/checklist"},
            "account_id": "page-1",
            "connected_account_id": "page-1",
            "permissions": {"instagram_manage_messages"},
        }

    def test_only_matching_unique_comments_become_review_drafts(self):
        drafts = draft_keyword_replies(**self.base())
        self.assertEqual(len(drafts), 2)
        self.assertEqual([item["comment_id"] for item in drafts], ["c1", "c2"])
        self.assertTrue(all(item["status"] == "approval_required" for item in drafts))
        self.assertTrue(all(item["send_enabled"] is False for item in drafts))

    def test_requires_selected_account_and_messaging_permission(self):
        args = self.base()
        args["connected_account_id"] = "other"
        with self.assertRaises(PermissionError):
            draft_keyword_replies(**args)
        args = self.base()
        args["permissions"] = set()
        with self.assertRaises(PermissionError):
            draft_keyword_replies(**args)

    def test_rejects_non_https_keyword_links(self):
        args = self.base()
        args["keyword_links"] = {"guide": "http://example.com"}
        with self.assertRaises(ValueError):
            draft_keyword_replies(**args)

if __name__ == "__main__":
    unittest.main()
