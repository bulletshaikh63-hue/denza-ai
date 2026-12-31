import math
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from denza.page_profiles import approve_feedback_suggestion, load_page_profile


class FeedbackLearningEvidenceTests(unittest.TestCase):
    def suggestion(self, **overrides):
        value = {
            "account_id": "page_one",
            "platform": "instagram",
            "dimension": "hook_type",
            "value": "question",
            "sample_count": 4,
            "uplift_ratio": 1.4,
            "eligible_for_approval": True,
            "approval_block_reason": None,
            "evidence_provenance": {
                "source": "user_imported_platform_insights_csv",
                "freshness_status": "fresh",
                "invalid_or_future_date_count": 0,
                "imported_at": "2026-12-31T12:00:00+00:00",
            },
        }
        value.update(overrides)
        return value

    def test_requires_supported_platform(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "supported platform"):
                approve_feedback_suggestion(
                    tmp, "page_one", self.suggestion(platform="unknown"), human_approved=True
                )

    def test_rejects_non_integer_sample_counts(self):
        with tempfile.TemporaryDirectory() as tmp:
            for value in (True, 3.5, "4", None):
                with self.subTest(sample_count=value), self.assertRaisesRegex(ValueError, "sample_count"):
                    approve_feedback_suggestion(
                        tmp, "page_one", self.suggestion(sample_count=value), human_approved=True
                    )

    def test_rejects_non_numeric_or_non_finite_uplift(self):
        with tempfile.TemporaryDirectory() as tmp:
            for value in (True, "1.4", float("nan"), float("inf"), float("-inf")):
                with self.subTest(uplift_ratio=value), self.assertRaisesRegex(ValueError, "uplift_ratio|finite"):
                    approve_feedback_suggestion(
                        tmp, "page_one", self.suggestion(uplift_ratio=value), human_approved=True
                    )

    def test_valid_approved_feedback_updates_only_selected_page(self):
        with tempfile.TemporaryDirectory() as tmp:
            profile = approve_feedback_suggestion(
                tmp, "page_one", self.suggestion(), human_approved=True
            )
            self.assertEqual(profile["preferred_hooks"], ["question"])
            self.assertEqual(load_page_profile(tmp, "page_one")["preferred_hooks"], ["question"])
            self.assertEqual(load_page_profile(tmp, "page_two")["preferred_hooks"], [])


if __name__ == "__main__":
    unittest.main()
