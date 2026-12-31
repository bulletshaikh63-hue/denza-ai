import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from denza.long_video import ClipWindow, TranscriptSegment
from denza.reference_analysis import analyze_reference_video, ReferenceAnalysisError


class ReferenceAnalysisTests(unittest.TestCase):
    def test_returns_original_recreation_guidance_without_copying_script(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp)/"reference.mp4"
            source.write_bytes(b"source")
            with patch("denza.reference_analysis.probe_duration", return_value=80), patch(
                "denza.reference_analysis.transcribe_video", return_value=[TranscriptSegment(0, 5, "How this workflow works?")]
            ), patch("denza.reference_analysis.select_clip_windows", return_value=[ClipWindow(0, 30, 7.2, "Hook")]):
                result = analyze_reference_video(source)
            self.assertFalse(result["recreation_guidance"]["copy_verbatim_dialogue"])
            self.assertTrue(result["human_review_required"])
            self.assertEqual(result["structure"][0]["attention_score"], 7.2)

    def test_rejects_non_integer_or_out_of_range_section_limits(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "reference.mp4"
            source.write_bytes(b"source")
            for value in (True, 1.5, "4", 0, 13):
                with self.subTest(max_sections=value), self.assertRaises(ReferenceAnalysisError):
                    analyze_reference_video(source, max_sections=value)

    def test_rejects_invalid_language_options(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "reference.mp4"
            source.write_bytes(b"source")
            for value in (True, 123, "x" * 33, "en\\nUS"):
                with self.subTest(language=value), self.assertRaises(ReferenceAnalysisError):
                    analyze_reference_video(source, language=value)

    def test_missing_source_rejected(self):
        with self.assertRaises(ReferenceAnalysisError):
            analyze_reference_video("/missing/reference.mp4")


if __name__ == "__main__":
    unittest.main()
