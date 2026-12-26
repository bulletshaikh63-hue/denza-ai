import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from denza.clip_render import ClipRenderError, render_authorized_clip


class ClipRenderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.source = self.root / "owned.mp4"
        self.source.write_bytes(b"source fixture")
        self.output = self.root / "out" / "clip.mp4"

    def tearDown(self):
        self.tmp.cleanup()

    @patch("denza.clip_render.media_duration", side_effect=[120.0, 15.0])
    @patch("denza.clip_render.subprocess.run")
    @patch("denza.clip_render.shutil.which", return_value="/usr/bin/ffmpeg")
    def test_renders_vertical_approval_only_draft(self, _which, run, _duration):
        def create_output(command, **kwargs):
            Path(command[-1]).write_bytes(b"rendered mp4")
        run.side_effect = create_output
        result = render_authorized_clip(
            self.source, self.output, authorized=True,
            start_seconds=10, end_seconds=25,
        )
        self.assertEqual(result["status"], "draft_approval_required")
        self.assertFalse(result["published"])
        self.assertEqual(result["duration_sec"], 15.0)
        self.assertIn("crop=1080:1920", run.call_args.args[0][run.call_args.args[0].index("-vf") + 1])

    @patch("denza.clip_render.media_duration", side_effect=[120.0, 15.0])
    @patch("denza.clip_render.subprocess.run")
    @patch("denza.clip_render.shutil.which", return_value="/usr/bin/ffmpeg")
    def test_optional_audio_normalization_is_explicit(self, _which, run, _duration):
        def create_output(command, **kwargs):
            Path(command[-1]).write_bytes(b"rendered mp4")
        run.side_effect = create_output
        result = render_authorized_clip(
            self.source, self.output, authorized=True,
            start_seconds=10, end_seconds=25, normalize_audio=True,
        )
        command = run.call_args.args[0]
        self.assertIn("loudnorm=I=-16:TP=-1.5:LRA=11", command)
        self.assertTrue(result["audio_normalization_requested"])

    def test_refuses_to_overwrite_existing_output_by_default(self):
        self.output.parent.mkdir(parents=True)
        self.output.write_bytes(b"keep existing")
        with patch("denza.clip_render.shutil.which", return_value="/usr/bin/ffmpeg"):
            with self.assertRaises(FileExistsError):
                render_authorized_clip(
                    self.source, self.output, authorized=True,
                    start_seconds=0, end_seconds=10,
                )
        self.assertEqual(self.output.read_bytes(), b"keep existing")

    def test_rejects_edit_ranges_outside_selected_clip(self):
        with self.assertRaisesRegex(ValueError, "inside the selected clip"):
            render_authorized_clip(
                self.source, self.output, authorized=True,
                start_seconds=10, end_seconds=25, remove_ranges=[(8, 12)],
            )

    def test_rejects_overlapping_edit_ranges(self):
        with self.assertRaisesRegex(ValueError, "sorted and non-overlapping"):
            render_authorized_clip(
                self.source, self.output, authorized=True,
                start_seconds=0, end_seconds=25,
                remove_ranges=[(5, 10), (9, 12)],
            )

    def test_rejects_non_finite_edit_ranges(self):
        with self.assertRaisesRegex(ValueError, "finite"):
            render_authorized_clip(
                self.source, self.output, authorized=True,
                start_seconds=0, end_seconds=25,
                remove_ranges=[(float("nan"), 10)],
            )
    def test_requires_literal_true_authorization(self):
        for value in (1, "yes", None):
            with self.subTest(value=value), self.assertRaises(PermissionError):
                render_authorized_clip(self.source, self.output, authorized=value,
                    start_seconds=0, end_seconds=10)

    def test_rejects_non_finite_or_boolean_clip_timestamps(self):
        for start, end in ((float("nan"), 10), (0, float("inf")), (True, 10), (0, False)):
            with self.subTest(start=start, end=end), self.assertRaises(ValueError):
                render_authorized_clip(self.source, self.output, authorized=True,
                    start_seconds=start, end_seconds=end)

    def test_rejects_invalid_dimensions_timeout_and_flags(self):
        cases = (
            {"width": True}, {"height": 640.0}, {"timeout_seconds": True},
            {"timeout_seconds": 1.5}, {"overwrite": 1},
            {"normalize_audio": "false"}, {"ffmpeg_bin": " "},
        )
        for kwargs in cases:
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                render_authorized_clip(self.source, self.output, authorized=True,
                    start_seconds=0, end_seconds=10, **kwargs)

    def test_rejects_string_remove_ranges(self):
        with self.assertRaisesRegex(ValueError, "iterable of timestamp pairs"):
            render_authorized_clip(self.source, self.output, authorized=True,
                start_seconds=0, end_seconds=10, remove_ranges="5,7")

    def test_requires_explicit_authorization(self):
        with self.assertRaises(PermissionError):
            render_authorized_clip(
                self.source, self.output, authorized=False,
                start_seconds=0, end_seconds=10,
            )

    @patch("denza.clip_render.media_duration", return_value=10.0)
    @patch("denza.clip_render.shutil.which", return_value="/usr/bin/ffmpeg")
    def test_rejects_end_beyond_source(self, _which, _duration):
        with self.assertRaisesRegex(ValueError, "exceeds"):
            render_authorized_clip(
                self.source, self.output, authorized=True,
                start_seconds=0, end_seconds=11,
            )

    @patch("denza.clip_render.shutil.which", return_value=None)
    def test_reports_missing_ffmpeg(self, _which):
        with self.assertRaises(ClipRenderError):
            render_authorized_clip(
                self.source, self.output, authorized=True,
                start_seconds=0, end_seconds=10,
            )


if __name__ == "__main__":
    unittest.main()
