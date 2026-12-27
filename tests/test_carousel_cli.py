import contextlib
import io
import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from denza.carousel import CarouselDraft, CarouselSlide
from denza.cli import main


class CarouselCliTests(unittest.TestCase):
    def test_carousel_command_generates_and_exports_local_draft(self):
        draft = CarouselDraft(
            topic="Science",
            slides=(
                CarouselSlide("First", "First original slide."),
                CarouselSlide("Second", "Second original slide."),
                CarouselSlide("Third", "Third original slide."),
            ),
        )
        result = SimpleNamespace(
            slide_paths=(Path("out/slide-01.png"), Path("out/slide-02.png"), Path("out/slide-03.png")),
            archive_path=Path("out/carousel.zip"),
            manifest_path=Path("out/manifest.json"),
            width=1080,
            height=1350,
        )
        output = io.StringIO()
        with patch("denza.cli.generate_carousel_draft", return_value=(draft, "gemini")) as generate:
            with patch("denza.cli.render_carousel", return_value=result) as render:
                with contextlib.redirect_stdout(output):
                    main(["carousel", "--topic", "Science", "--language", "english", "--theme", "paper"])
        generate.assert_called_once()
        render.assert_called_once_with(draft, "output/carousels", theme="paper")
        payload = json.loads(output.getvalue())
        self.assertEqual(payload["status"], "approval_required")
        self.assertEqual(payload["provider"], "gemini")
        self.assertEqual(payload["archive"], "out/carousel.zip")
        self.assertEqual(payload["manifest"], "out/manifest.json")


    def test_failed_quality_gate_prevents_rendering(self):
        draft = CarouselDraft(
            topic="Risky claim",
            slides=(
                CarouselSlide("First", "A useful short explanation."),
                CarouselSlide("Second", "Another useful explanation."),
                CarouselSlide("Third", "One final practical takeaway."),
            ),
        )
        output = io.StringIO()
        failed_qc = {
            "score": 40, "passed": False, "status": "approval_required",
            "publishable": False, "checks": [], "manual_fact_check_required": True,
        }
        with patch("denza.cli.generate_carousel_draft", return_value=(draft, "gemini")):
            with patch("denza.cli.evaluate_carousel_draft", return_value=failed_qc):
                with patch("denza.cli.render_carousel") as render:
                    with contextlib.redirect_stdout(output):
                        with self.assertRaises(SystemExit) as exit_info:
                            main(["carousel", "--topic", "Risky claim"])
        self.assertEqual(exit_info.exception.code, 3)
        render.assert_not_called()
        payload = json.loads(output.getvalue())
        self.assertFalse(payload["rendered"])
        self.assertFalse(payload["qc"]["passed"])

if __name__ == "__main__":
    unittest.main()
