import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from denza import cli
from denza.carousel import CarouselDraft, CarouselSlide


class CarouselWorkflowAcceptanceTests(unittest.TestCase):
    def setUp(self):
        self.draft = CarouselDraft(
            topic="Solar energy basics",
            slides=(
                CarouselSlide("Start with sunlight", "Solar panels turn sunlight into usable electrical energy."),
                CarouselSlide("Explain the process", "Cells create current that an inverter makes useful."),
                CarouselSlide("Finish with context", "System size and local conditions affect actual output."),
            ),
        )

    def _in_temp_directory(self, path):
        previous = os.getcwd()
        os.chdir(path)
        self.addCleanup(os.chdir, previous)

    def test_draft_stage_persists_review_json_without_rendering(self):
        with tempfile.TemporaryDirectory() as tmp:
            self._in_temp_directory(tmp)
            with patch("denza.util.root_dir", return_value=Path(tmp)), \
                 patch("denza.cli.generate_carousel_draft", return_value=(self.draft, "gemini")), \
                 patch("denza.cli.render_carousel") as render:
                cli.main([
                    "carousel", "--stage", "draft", "--topic", self.draft.topic,
                    "--slides", "3", "--style-preset", "minimal",
                    "--caption-style", "concise", "--analysis-brief", "Beginner audience.",
                ])
            saved = Path("output/carousel-drafts/drafts.json")
            payload = json.loads(saved.read_text(encoding="utf-8"))
            self.assertEqual(payload["status"], "approval_required")
            self.assertEqual(len(payload["drafts"]), 1)
            self.assertEqual(payload["drafts"][0]["provider"], "gemini")
            self.assertEqual(payload["drafts"][0]["style_preset"], "minimal")
            self.assertFalse(payload["drafts"][0].get("rendered", False))
            render.assert_not_called()

    def test_render_stage_fails_closed_without_human_approval(self):
        with patch("denza.util.root_dir", return_value=Path(".")), \
             patch("denza.cli.render_carousel") as render, \
             self.assertRaises(SystemExit) as raised:
            cli.main(["carousel", "--stage", "render", "--draft-file", "missing.json"])
        self.assertEqual(raised.exception.code, 2)
        render.assert_not_called()

    def test_approved_render_revalidates_draft_before_png_zip_creation(self):
        with tempfile.TemporaryDirectory() as tmp:
            self._in_temp_directory(tmp)
            draft_path = Path("approved-drafts.json")
            draft_path.write_text(json.dumps({
                "schema_version": 1,
                "status": "approval_required",
                "drafts": [{
                    "id": "carousel-01",
                    "topic": self.draft.topic,
                    "status": "approval_required",
                    "theme": "paper",
                    "provider": "gemini",
                    "slides": [
                        {"title": slide.title, "body": slide.body, "visual_hint": slide.visual_hint}
                        for slide in self.draft.slides
                    ],
                }],
            }), encoding="utf-8")
            fake_result = SimpleNamespace(
                slide_paths=(Path("output/carousels/carousel-01/slide-01.png"),),
                archive_path=Path("output/carousels/carousel-01/carousel.zip"),
                manifest_path=Path("output/carousels/carousel-01/manifest.json"),
                width=1080, height=1350,
            )
            with patch("denza.util.root_dir", return_value=Path(tmp)), \
                 patch("denza.cli.render_carousel", return_value=fake_result) as render:
                cli.main([
                    "carousel", "--stage", "render", "--approved",
                    "--draft-file", str(draft_path), "--output", "output/carousels",
                ])
            render.assert_called_once()
            self.assertEqual(render.call_args.kwargs["theme"], "paper")


if __name__ == "__main__":
    unittest.main()
