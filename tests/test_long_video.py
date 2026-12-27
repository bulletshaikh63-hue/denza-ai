import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from denza.long_video import (
    ClipWindow, LongVideoError, TranscriptSegment, _srt_time,
    _build_crop_x_expression, create_long_video_clips, select_clip_windows, trim_silent_edges, write_clip_srt,
)


class LongVideoTests(unittest.TestCase):
    def setUp(self):
        self.segments = [
            TranscriptSegment(0, 8, "Here is why this important change matters?"),
            TranscriptSegment(8, 18, "The solution is actually simpler than expected."),
            TranscriptSegment(70, 82, "Another useful point because this mistake is common."),
            TranscriptSegment(82, 95, "Remember the important lesson and apply it."),
        ]

    def test_selects_ranked_non_overlapping_windows(self):
        clips = select_clip_windows(self.segments, 140, max_clips=3,
                                    min_clip_seconds=20, max_clip_seconds=40)
        self.assertTrue(clips)
        self.assertLessEqual(len(clips), 3)
        for left, right in zip(clips, clips[1:]):
            self.assertLessEqual(left.end, right.start)

    def test_rejects_empty_transcript_and_bad_limits(self):
        with self.assertRaises(LongVideoError):
            select_clip_windows([], 100)
        with self.assertRaises(LongVideoError):
            select_clip_windows(self.segments, 100, min_clip_seconds=60, max_clip_seconds=20)

    def test_srt_is_relative_to_clip_window(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_clip_srt(self.segments, ClipWindow(5, 25, 1, "Title"), Path(tmp) / "clip.srt")
            content = path.read_text(encoding="utf-8")
            self.assertIn("00:00:00,000 --> 00:00:03,000", content)
            self.assertIn("00:00:03,000 --> 00:00:13,000", content)

    def test_face_crop_expression_interpolates_between_samples(self):
        expression = _build_crop_x_expression([(0, 100), (2, 300), (4, 200)], 500)
        self.assertIn("if(lt(t\\,2.000)", expression)
        self.assertIn("if(lt(t\\,4.000)", expression)
        self.assertIn("200.000", expression)

    def test_face_crop_expression_clamps_positions(self):
        expression = _build_crop_x_expression([(0, -50), (2, 900)], 400)
        self.assertIn("0.000", expression)
        self.assertIn("400.000)", expression)

    def test_trim_silent_edges_uses_transcript_boundaries(self):
        window = ClipWindow(0, 30, 4.2, "Speech clip")
        segments = [
            TranscriptSegment(6, 9, "Opening statement"),
            TranscriptSegment(12, 18, "Main point"),
        ]
        trimmed = trim_silent_edges(segments, window, padding_seconds=0.5)
        self.assertEqual(trimmed.start, 5.5)
        self.assertEqual(trimmed.end, 18.5)
        self.assertEqual(trimmed.score, window.score)

    def test_trim_silent_edges_keeps_too_short_results(self):
        window = ClipWindow(0, 10, 2.0, "Short")
        trimmed = trim_silent_edges([TranscriptSegment(4, 5, "Hi")], window)
        self.assertEqual(trimmed, window)

    def test_timestamp_format(self):
        self.assertEqual(_srt_time(61.25), "00:01:01,250")

    @patch("denza.long_video.export_vertical_clip")
    @patch("denza.long_video.probe_duration", return_value=140.0)
    def test_pipeline_writes_review_manifest_and_srt(self, _probe, export):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source.mp4"
            source.write_bytes(b"test")
            out = Path(tmp) / "clips"
            manifest = create_long_video_clips(source, out, transcriber=lambda _p: self.segments,
                                               max_clips=2, min_clip_seconds=20, max_clip_seconds=40)
            self.assertEqual(manifest["clip_count"], 2)
            self.assertTrue(manifest["approval_required"])
            self.assertFalse(manifest["published"])
            self.assertTrue((out / "manifest.json").is_file())
            self.assertTrue(list(out.glob("*.srt")))
            self.assertEqual(export.call_count, 2)

    def test_missing_source_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(LongVideoError):
                create_long_video_clips(Path(tmp) / "missing.mp4", Path(tmp) / "out")


if __name__ == "__main__":
    unittest.main()
