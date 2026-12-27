import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from denza.page_profiles import (
    apply_page_profile, list_page_profiles, load_page_profile,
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

if __name__ == "__main__":
    unittest.main()
