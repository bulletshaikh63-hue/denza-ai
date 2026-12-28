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


if __name__ == "__main__":
    unittest.main()
