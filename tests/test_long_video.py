import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from denza.long_video import (
    ClipWindow, LongVideoError, TranscriptSegment, _srt_time,
    _build_crop_x_expression, build_keep_intervals, create_live_segment_clips, create_long_video_clips, detect_silence_intervals,
    export_vertical_clip, select_clip_windows, trim_silent_edges, write_clip_srt,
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

    def test_incremental_live_results_are_ranked_into_one_manifest(self):
        from denza.long_video import finalize_incremental_live_manifest
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            (output / "segment_000").mkdir()
            (output / "segment_001").mkdir()
            for folder in ("segment_000", "segment_001"):
                (output / folder / "clip.mp4").write_bytes(b"clip")
                (output / folder / "clip.srt").write_text("caption", encoding="utf-8")
            results = [
                {"source_segment": "live_segment_000.mp4", "source_duration_sec": 60,
                 "transcription_segments": 2, "clips": [{"id": "a", "score": 3,
                 "video": "segment_000/clip.mp4", "captions": "segment_000/clip.srt"}]},
                {"source_segment": "live_segment_001.mp4", "source_duration_sec": 60,
                 "transcription_segments": 4, "clips": [{"id": "b", "score": 9,
                 "video": "segment_001/clip.mp4", "captions": "segment_001/clip.srt"}]},
            ]
            result = finalize_incremental_live_manifest(results, output, max_clips=1)
            self.assertEqual(result["clips"][0]["id"], "b")
            self.assertEqual(result["source_duration_sec"], 120)
            self.assertEqual(result["transcription_segments"], 6)
            self.assertFalse((output / "segment_000" / "clip.mp4").exists())
            self.assertTrue((output / "manifest.json").is_file())

    def test_incremental_segment_processing_writes_separate_segment_folder(self):
        from denza.long_video import process_live_segment_incremental
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "live_segment_000.mp4"
            source.write_bytes(b"source")
            def fake_process(source, destination, **kwargs):
                destination.mkdir(parents=True, exist_ok=True)
                (destination / "clip_01.mp4").write_bytes(b"clip")
                (destination / "clip_01.srt").write_text("caption", encoding="utf-8")
                return {"source_duration_sec": 60, "transcription_segments": 3,
                        "clips": [{"id": "clip_01", "score": 7, "video": "clip_01.mp4",
                                   "captions": "clip_01.srt"}]}
            with patch("denza.long_video.create_long_video_clips", side_effect=fake_process):
                result = process_live_segment_incremental(source, root / "clips", 4)
            self.assertEqual(result["clips"][0]["video"], "segment_004/clip_01.mp4")
            self.assertTrue((root / "clips" / "segment_004" / "clip_01.mp4").is_file())

    def test_live_segments_create_one_ranked_root_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            inputs = root / "segments"
            inputs.mkdir()
            for name in ("live_segment_000.mp4", "live_segment_001.mp4", "live_segment_002.mp4"):
                (inputs / name).write_bytes(b"source")
            output = root / "clips"

            def fake_process(source, destination, **kwargs):
                destination.mkdir(parents=True, exist_ok=True)
                (destination / "clip_01.mp4").write_bytes(b"clip")
                (destination / "clip_01.srt").write_text("caption", encoding="utf-8")
                score = 9 if "001" in source.name else 4
                return {
                    "source_duration_sec": 60, "transcription_segments": 3,
                    "clips": [{"id": "clip_01", "score": score, "video": "clip_01.mp4",
                               "captions": "clip_01.srt", "status": "awaiting_human_review"}],
                }

            with patch("denza.long_video.create_long_video_clips", side_effect=fake_process):
                result = create_live_segment_clips(
                    list(inputs.glob("*.mp4")), output, max_clips=2
                )
            self.assertEqual(result["clip_count"], 2)
            self.assertEqual(result["clips"][0]["score"], 9)
            self.assertTrue((output / "manifest.json").is_file())
            self.assertTrue((output / result["clips"][0]["video"]).is_file())
            self.assertFalse((output / "segment_002" / "clip_01.mp4").exists())

    def test_build_keep_intervals_removes_internal_silence(self):
        self.assertEqual(build_keep_intervals(10, [(2, 3), (4, 6)]),
                         [(0.0, 2.0), (3.0, 4.0), (6.0, 10)])

    def test_silence_detector_parses_ffmpeg_output(self):
        fake = type('Completed', (), {'returncode': 0, 'stderr': 'silence_start: 1.000\\nsilence_end: 2.000\\nsilence_start: 4.000\\nsilence_end: 5.000', 'stdout': ''})()
        with patch('denza.long_video.subprocess.run', return_value=fake):
            intervals = detect_silence_intervals('source.mp4', ClipWindow(10, 20, 1, 'test'))
        self.assertEqual(intervals, [(1.0, 2.0), (4.0, 5.0)])

    def test_srt_timestamps_are_remapped_after_silence_removal(self):
        with tempfile.TemporaryDirectory() as tmp:
            segments = [TranscriptSegment(0, 2, 'First'), TranscriptSegment(3, 4, 'Second'), TranscriptSegment(6, 10, 'Third')]
            path = write_clip_srt(segments, ClipWindow(0, 10, 1, 'test'), Path(tmp) / 'mapped.srt', keep_intervals=[(0, 2), (3, 4), (6, 10)])
            content = path.read_text(encoding='utf-8')
            self.assertIn('00:00:02,000 --> 00:00:03,000', content)
            self.assertIn('00:00:03,000 --> 00:00:07,000', content)

    def test_export_filtergraph_keeps_video_audio_and_caption_timelines_aligned(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / 'clip.mp4'
            subtitles = Path(tmp) / 'clip.srt'
            subtitles.write_text('1\\n00:00:00,000 --> 00:00:01,000\\nHi\\n', encoding='utf-8')
            with patch('denza.long_video._run') as run:
                export_vertical_clip('source.mp4', ClipWindow(0, 10, 1, 'test'), output, subtitles, smart_reframe=False, keep_intervals=[(0, 2), (3, 10)])
            command = run.call_args.args[0]
            graph = command[command.index('-filter_complex') + 1]
            self.assertIn('concat=n=2:v=1:a=0', graph)
            self.assertIn('concat=n=2:v=0:a=1', graph)
            self.assertIn('atrim=start=3.000:end=10.000', graph)
            self.assertIn('subtitles=', graph)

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
            with patch('denza.long_video.detect_silence_intervals', return_value=None):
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
