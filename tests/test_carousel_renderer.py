import hashlib
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from PIL import Image

from denza.carousel import CarouselSlide, CarouselDraft
from denza.carousel_renderer import render_carousel


class CarouselRendererTests(unittest.TestCase):
    def make_draft(self):
        return CarouselDraft(
            topic="Science basics",
            slides=(
                CarouselSlide("Start with a question", "A short original explanation for the first slide.", "Use a simple question-mark graphic."),
                CarouselSlide("Explain the idea", "Break the idea into one clear and useful point."),
                CarouselSlide("End with a takeaway", "Summarize the lesson in fresh wording."),
            ),
        )

    def test_renders_png_slides_and_zip_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = render_carousel(self.make_draft(), tmp, theme="paper")
            self.assertEqual(len(result.slide_paths), 3)
            self.assertTrue(result.archive_path.is_file())
            self.assertTrue(result.manifest_path.is_file())
            manifest = json.loads(result.manifest_path.read_text(encoding="utf-8"))
            self.assertEqual(manifest["status"], "approval_required")
            self.assertEqual(manifest["topic"], "Science basics")
            self.assertEqual(manifest["theme"], "paper")
            self.assertEqual(manifest["slide_count"], 3)
            self.assertEqual(manifest["resolution"], {"width": 1080, "height": 1350})
            self.assertEqual(
                manifest["slides"][0]["sha256"],
                hashlib.sha256(result.slide_paths[0].read_bytes()).hexdigest(),
            )
            for path in result.slide_paths:
                with Image.open(path) as image:
                    self.assertEqual(image.size, (1080, 1350))
                    self.assertEqual(image.format, "PNG")
            with zipfile.ZipFile(result.archive_path) as archive:
                self.assertEqual(len(archive.namelist()), 4)
                self.assertEqual(archive.namelist()[0], "slide-01.png")
                self.assertIn("manifest.json", archive.namelist())
                archived_manifest = json.loads(archive.read("manifest.json"))
                self.assertEqual(archived_manifest["slide_count"], 3)

    def test_rejects_invalid_draft_theme_dimensions_and_brand(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                render_carousel(object(), tmp)
            with self.assertRaises(ValueError):
                render_carousel(self.make_draft(), tmp, theme="unknown")
            with self.assertRaises(ValueError):
                render_carousel(self.make_draft(), tmp, width=True)
            with self.assertRaises(ValueError):
                render_carousel(self.make_draft(), tmp, height=500)
            with self.assertRaises(ValueError):
                render_carousel(self.make_draft(), tmp, brand_name="")

    def test_refuses_non_approval_required_draft(self):
        draft = self.make_draft()
        invalid = CarouselDraft(topic=draft.topic, slides=draft.slides, status="approved")
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                render_carousel(invalid, tmp)


if __name__ == "__main__":
    unittest.main()
