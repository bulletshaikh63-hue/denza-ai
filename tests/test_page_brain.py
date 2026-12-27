import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from denza.page_brain import load_page_brain, save_page_brain, validate_brain


class PageBrainTests(unittest.TestCase):
    def test_isolates_each_page(self):
        with tempfile.TemporaryDirectory() as tmp:
            save_page_brain(tmp, "pageA", {"niche":"tech"})
            save_page_brain(tmp, "pageB", {"niche":"education"})
            self.assertEqual(load_page_brain(tmp, "pageA")["niche"], "tech")
            self.assertEqual(load_page_brain(tmp, "pageB")["niche"], "education")

    def test_rejects_path_traversal_and_invalid_duration(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                load_page_brain(tmp, "../secrets")
            with self.assertRaises(ValueError):
                save_page_brain(tmp, "page", {"target_duration_sec": 999})

    def test_default_lists_are_not_shared_between_calls(self):
        first = validate_brain({})
        first["content_pillars"].append("mutated")
        second = validate_brain({})
        self.assertEqual(second["content_pillars"], [])

    def test_rejects_boolean_duration(self):
        with self.assertRaises(ValueError):
            validate_brain({"target_duration_sec": True})


    def test_validates_and_persists_per_page_editing_style(self):
        with tempfile.TemporaryDirectory() as tmp:
            save_page_brain(tmp, "pageA", {
                "cut_style": "tight", "caption_font": "mono",
                "caption_color": "#12abEF", "caption_size": "large",
                "caption_position": "top", "aspect_ratio": "1:1",
                "music_volume_percent": 25,
            })
            page_a = load_page_brain(tmp, "pageA")
            page_b = load_page_brain(tmp, "pageB")
            self.assertEqual(page_a["cut_style"], "tight")
            self.assertEqual(page_a["caption_color"], "#12ABEF")
            self.assertEqual(page_a["aspect_ratio"], "1:1")
            self.assertEqual(page_b["cut_style"], "balanced")
            self.assertEqual(page_b["caption_font"], "sans")

    def test_rejects_invalid_style_values(self):
        invalid = [
            {"cut_style": "extreme"},
            {"caption_font": "unknown"},
            {"caption_color": "red"},
            {"caption_size": "huge"},
            {"caption_position": "outside"},
            {"aspect_ratio": "4:3"},
            {"music_volume_percent": True},
            {"music_volume_percent": 101},
        ]
        for style in invalid:
            with self.subTest(style=style):
                with self.assertRaises(ValueError):
                    validate_brain(style)

    def test_page_id_must_be_a_string(self):
        with tempfile.TemporaryDirectory() as tmp:
            for value in (True, 123, None):
                with self.subTest(value=value):
                    with self.assertRaises(ValueError):
                        load_page_brain(tmp, value)

if __name__ == "__main__":
    unittest.main()
