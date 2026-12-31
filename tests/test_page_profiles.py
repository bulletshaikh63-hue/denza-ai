import sys
import tempfile
from datetime import datetime, timedelta, timezone
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from denza.tts import build_ass
from denza.page_profiles import (
    apply_page_profile, approve_feedback_suggestion, list_page_profiles, load_page_profile,
    save_page_profile, validate_profile,
)

class PageProfileTests(unittest.TestCase):
    def test_profiles_are_isolated_and_persistent(self):
        with tempfile.TemporaryDirectory() as tmp:
            save_page_profile(tmp, "brand_one", {"niche": "technology"})
            save_page_profile(tmp, "brand_two", {"niche": "education"})
            self.assertEqual(load_page_profile(tmp, "brand_one")["niche"], "technology")
            self.assertEqual(load_page_profile(tmp, "brand_two")["niche"], "education")
            self.assertEqual(list_page_profiles(tmp), ["brand_one", "brand_two"])

    def test_rejects_traversal_and_bad_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            for page_id in ("../outside", "", "x/y", 12):
                with self.subTest(page_id=page_id), self.assertRaises(ValueError):
                    load_page_profile(tmp, page_id)
        for value in (True, 9, 181):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_profile({"target_duration_sec": value})
        for invalid in ("4:3", ["9:16"], None):
            with self.subTest(framing=invalid), self.assertRaises(ValueError):
                validate_profile({"framing": invalid})

    def test_defaults_are_not_shared(self):
        first = validate_profile({})
        first["content_pillars"].append("mutated")
        self.assertEqual(validate_profile({})["content_pillars"], [])

    def test_renderer_applies_page_caption_style_and_footer(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "captions.ass"
            build_ass(
                [(0.0, 1.0, "Page profile caption")], 1.5,
                "Headline", "Brand", output, 720, 1280,
                style={
                    "caption_font": "serif", "caption_color": "#12AB34",
                    "caption_size": "large", "caption_position": "top",
                    "caption_footer": "Follow for updates",
                },
            )
            rendered = output.read_text(encoding="utf-8")
            self.assertIn("Style: Main,DejaVu Serif,53,&H0034AB12", rendered)
            self.assertIn("0,8,56,56,150,1", rendered)
            self.assertIn("Footer,,0,0,0,,Follow for updates", rendered)

    def test_profile_instructions_use_real_newlines_and_support_empty_brain(self):
        effective = apply_page_profile({}, validate_profile({
            "brand_voice": "friendly",
            "audience": "new creators",
            "caption_style": "short readable lines",
            "content_pillars": ["education", "behind the scenes"],
        }))
        self.assertEqual(
            effective["custom_instructions"],
            "Page brand voice: friendly\nTarget audience: new creators\n"
            "Caption style: short readable lines\nContent pillars: education, behind the scenes",
        )
        self.assertNotIn("\\n", effective["custom_instructions"])


    def test_feedback_learning_requires_approval_and_page_scoped_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            suggestion = {"account_id": "brand_one", "platform": "instagram", "dimension": "hook_type",
                          "value": "question", "sample_count": 4, "uplift_ratio": 1.6,
                          "eligible_for_approval": True, "approval_block_reason": None,
                          "evidence_provenance": {"source": "user_imported_platform_insights_csv",
                              "freshness_status": "fresh", "invalid_or_future_date_count": 0,
                              "imported_at": "2026-12-31T12:00:00+00:00"}}
            with self.assertRaisesRegex(ValueError, "Human approval"):
                approve_feedback_suggestion(tmp, "brand_one", suggestion, human_approved=False)
            with self.assertRaisesRegex(ValueError, "selected page"):
                approve_feedback_suggestion(tmp, "brand_two", suggestion, human_approved=True)
            weak = {**suggestion, "sample_count": 2}
            with self.assertRaisesRegex(ValueError, "three samples"):
                approve_feedback_suggestion(tmp, "brand_one", weak, human_approved=True)
            profile = approve_feedback_suggestion(tmp, "brand_one", suggestion, human_approved=True)
            self.assertEqual(profile["preferred_hooks"], ["question"])
            effective = apply_page_profile({}, profile)
            self.assertIn("Preferred hooks supported by approved page analytics: question",
                          effective["custom_instructions"])

    def test_profile_overlay_does_not_mutate_legacy_brain(self):
        brain = {"language": "hinglish", "custom_instructions": "base",
                 "banned_words": ["spam"]}
        effective = apply_page_profile(brain, validate_profile({
            "language": "hindi", "brand_voice": "friendly",
            "banned_words": ["fake"], "framing": "1:1",
        }))
        self.assertEqual(brain["language"], "hinglish")
        self.assertEqual(effective["language"], "hindi")
        self.assertEqual(effective["banned_words"], ["spam", "fake"])
        self.assertEqual(effective["page_framing"], "1:1")


    def test_feedback_learning_rejects_missing_stale_or_invalid_provenance(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = {"account_id": "brand_one", "platform": "youtube", "dimension": "content_pillar",
                    "value": "education", "sample_count": 5, "uplift_ratio": 1.7,
                    "eligible_for_approval": True, "approval_block_reason": None,
                    "evidence_provenance": {"source": "user_imported_platform_insights_csv",
                        "freshness_status": "fresh", "invalid_or_future_date_count": 0,
                        "imported_at": "2026-12-31T12:00:00+00:00"}}
            cases = [
                {key: value for key, value in base.items() if key != "evidence_provenance"},
                {**base, "evidence_provenance": {**base["evidence_provenance"], "freshness_status": "stale"}},
                {**base, "evidence_provenance": {**base["evidence_provenance"], "invalid_or_future_date_count": 1}},
                {**base, "evidence_provenance": {**base["evidence_provenance"], "source": "unknown"}},
                {**base, "evidence_provenance": {**base["evidence_provenance"], "imported_at": "not-a-date"}},
                {**base, "eligible_for_approval": False},
            ]
            for suggestion in cases:
                with self.subTest(suggestion=suggestion), self.assertRaises(ValueError):
                    approve_feedback_suggestion(tmp, "brand_one", suggestion, human_approved=True)


    def test_feedback_learning_rejects_expired_and_future_import_timestamps(self):
        today = datetime.now(timezone.utc).date()
        base = {"account_id": "brand_one", "platform": "instagram", "dimension": "hook_type",
                "value": "question", "sample_count": 4, "uplift_ratio": 1.6,
                "eligible_for_approval": True, "approval_block_reason": None,
                "evidence_provenance": {"source": "user_imported_platform_insights_csv",
                    "freshness_status": "fresh", "invalid_or_future_date_count": 0,
                    "imported_at": today.isoformat() + "T00:00:00+00:00"}}
        for evidence_date in (today - timedelta(days=31), today + timedelta(days=1)):
            suggestion = {**base, "evidence_provenance": {
                **base["evidence_provenance"],
                "imported_at": evidence_date.isoformat() + "T00:00:00+00:00"}}
            with tempfile.TemporaryDirectory() as tmp:
                with self.subTest(imported_at=evidence_date), self.assertRaisesRegex(ValueError, "no more than 30 days"):
                    approve_feedback_suggestion(tmp, "brand_one", suggestion, human_approved=True)


if __name__ == "__main__":
    unittest.main()
