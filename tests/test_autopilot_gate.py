import unittest
from unittest.mock import patch
from denza.pipeline import autopilot_is_ready


class AutopilotGateTests(unittest.TestCase):
    @patch("denza.pipeline.publish.has_instagram_creds", return_value=True)
    def test_requires_explicit_enablement_ten_approvals_and_instagram(self, creds):
        base = {"autopilot_enabled": True, "auto_post_instagram": True}
        self.assertTrue(autopilot_is_ready(base, {"approval_streak": 10}))
        self.assertFalse(autopilot_is_ready(base, {"approval_streak": 9}))
        self.assertFalse(autopilot_is_ready({**base, "autopilot_enabled": False}, {"approval_streak": 10}))
        self.assertFalse(autopilot_is_ready({**base, "auto_post_instagram": False}, {"approval_streak": 10}))

    @patch("denza.pipeline.publish.has_instagram_creds", return_value=False)
    def test_missing_instagram_credentials_fails_closed(self, creds):
        self.assertFalse(autopilot_is_ready(
            {"autopilot_enabled": True, "auto_post_instagram": True}, {"approval_streak": 10}
        ))

    @patch("denza.pipeline.publish.has_instagram_creds", return_value=True)
    def test_youtube_setting_does_not_affect_instagram_gate(self, creds):
        self.assertTrue(autopilot_is_ready(
            {"autopilot_enabled": True, "auto_post_instagram": True, "auto_post_youtube": True},
            {"approval_streak": 10}
        ))


if __name__ == "__main__":
    unittest.main()
