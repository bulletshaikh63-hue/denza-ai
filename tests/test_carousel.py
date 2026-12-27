import json
import re
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from denza.carousel import create_carousel, normalize_carousel


class CarouselTests(unittest.TestCase):
    def test_partial_model_output_uses_safe_six_slide_fallback(self):
        result = normalize_carousel(
            {"title": "Topic", "slides": [{"heading": "Only one", "body": "Not enough"}]},
            "Topic", "Source summary", "english"
        )
        self.assertEqual(len(result["slides"]), 6)
        self.assertEqual(result["slides"][0]["heading"], "Topic")
        self.assertNotIn("Source summary", " ".join(slide["body"] for slide in result["slides"]))

    def test_normalizes_model_slide_text_and_limits(self):
        raw = {
            "title": "A title",
            "slides": [
                {"label": "POINT", "heading": "H" * 100, "body": "B" * 400, "takeaway": "T" * 120}
                for _ in range(6)
            ],
        }
        result = normalize_carousel(raw, "Topic", "", "english")
        self.assertEqual(len(result["slides"]), 6)
        self.assertEqual(len(result["slides"][0]["heading"]), 70)
        self.assertEqual(len(result["slides"][0]["body"]), 260)
        self.assertEqual(len(result["slides"][0]["takeaway"]), 90)

    @patch("denza.carousel.complete_json", return_value=(None, "fallback"))
    def test_creates_six_slide_pngs_manifest_and_zip(self, complete):
        with tempfile.TemporaryDirectory() as tmp:
            result = create_carousel(
                "AI tools for creators",
                {"brand_name": "Denza", "language": "english"},
                Path(tmp) / "carousel",
                "https://example.com/source",
                "A source summary with useful context."
            )
            self.assertEqual(result["slide_count"], 6)
            self.assertTrue(result["approval_required"])
            self.assertFalse(result["published"])
            pdf_path = Path(result["pdf_path"])
            self.assertTrue(pdf_path.is_file())
            pdf_bytes = pdf_path.read_bytes()
            self.assertTrue(pdf_bytes.startswith(b"%PDF-"))
            self.assertEqual(len(re.findall(rb"/Type\\s*/Page\\b", pdf_bytes)), 6)
            manifest = json.loads(Path(result["manifest_path"]).read_text(encoding="utf-8"))
            self.assertEqual(manifest["pdf_file"], "denza-carousel.pdf")
            self.assertEqual(len(manifest["slides"]), 6)
            self.assertEqual(manifest["source_url"], "https://example.com/source")
            with zipfile.ZipFile(result["zip_path"]) as archive:
                names = archive.namelist()
                self.assertIn("manifest.json", names)
                self.assertIn("denza-carousel.pdf", names)
                self.assertEqual(len([name for name in names if name.endswith(".png")]), 6)
            first_slide = Path(result["manifest_path"]).parent / "slides" / "slide-01.png"
            with Image.open(first_slide) as image:
                self.assertEqual(image.size, (1080, 1350))
            complete.assert_called_once()

    @patch("denza.carousel.complete_json")
    def test_banned_phrases_force_safe_fallback(self, complete):
        raw = {
            "title": "Risky claim",
            "slides": [
                {"label": "POINT", "heading": "Guaranteed profit", "body": "Guaranteed profit is certain.", "takeaway": ""}
                for _ in range(6)
            ],
        }
        complete.return_value = (raw, "gemini")
        with tempfile.TemporaryDirectory() as tmp:
            result = create_carousel(
                "A practical topic",
                {"brand_name": "Denza", "language": "english", "banned_words": ["guaranteed profit"]},
                Path(tmp) / "carousel",
                "https://example.com/source",
                "Summary"
            )
            manifest = json.loads(Path(result["manifest_path"]).read_text(encoding="utf-8"))
            all_text = " ".join(slide["heading"] + " " + slide["body"] for slide in manifest["slides"]).lower()
            self.assertEqual(result["provider"], "fallback_safety")
            self.assertNotIn("guaranteed profit", all_text)

    @patch("denza.carousel.complete_json")
    def test_hype_claims_force_safe_fallback_without_custom_banned_words(self, complete):
        raw = {
            "title": "Unverified claim",
            "slides": [
                {"label": "POINT", "heading": "100% guaranteed", "body": "This result is guaranteed.", "takeaway": ""}
                for _ in range(6)
            ],
        }
        complete.return_value = (raw, "gemini")
        with tempfile.TemporaryDirectory() as tmp:
            result = create_carousel(
                "A practical topic",
                {"brand_name": "Denza", "language": "english", "banned_words": []},
                Path(tmp) / "carousel",
                "https://example.com/source",
                "Summary"
            )
            self.assertEqual(result["provider"], "fallback_safety")

    @patch("denza.carousel.complete_json")
    def test_rejects_misleading_topic_before_model_call(self, complete):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "banned or misleading"):
                create_carousel(
                    "100% guaranteed profit",
                    {"banned_words": ["guaranteed profit"]},
                    Path(tmp),
                    "https://example.com/source",
                    "Summary"
                )
            complete.assert_not_called()

    @patch("denza.carousel.complete_json")
    def test_missing_source_context_uses_fallback_without_llm(self, complete):
        with tempfile.TemporaryDirectory() as tmp:
            result = create_carousel(
                "A practical topic",
                {"brand_name": "Denza", "language": "english"},
                Path(tmp) / "carousel",
                "https://example.com/source",
                ""
            )
            self.assertEqual(result["provider"], "fallback_no_source_context")
            self.assertEqual(result["slide_count"], 6)
            manifest = json.loads(Path(result["manifest_path"]).read_text(encoding="utf-8"))
            fallback_text = " ".join(slide["body"] for slide in manifest["slides"]).lower()
            self.assertIn("no verified source summary was supplied", fallback_text)
            self.assertNotIn("the source provides context", fallback_text)
            complete.assert_not_called()

    @patch("denza.carousel.complete_json")
    def test_rejects_non_https_source_before_model_call(self, complete):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "HTTPS"):
                create_carousel("Topic", {}, Path(tmp), "http://example.com/source", "summary")
            complete.assert_not_called()


if __name__ == "__main__":
    unittest.main()
