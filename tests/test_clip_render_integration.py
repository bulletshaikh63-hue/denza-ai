import shutil
import sys
import subprocess
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from denza.clip_render import render_authorized_clip
from denza.util import media_duration


@unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg is required for integration test")
class ClipRenderIntegrationTests(unittest.TestCase):
    def test_real_ffmpeg_applies_transcript_cut_to_audio_and_video(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source.mp4"
            output = root / "edited.mp4"
            subprocess.run([
                "ffmpeg", "-y", "-v", "error",
                "-f", "lavfi", "-i", "color=c=blue:s=640x360:d=5",
                "-f", "lavfi", "-i", "sine=frequency=440:duration=5",
                "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                "-c:a", "aac", str(source),
            ], check=True, timeout=60)
            result = render_authorized_clip(
                source, output, authorized=True, start_seconds=0, end_seconds=5,
                width=360, height=640, remove_ranges=[(2, 3)],
            )
            self.assertTrue(output.is_file())
            self.assertEqual(result["edit_ranges_applied"], 1)
            self.assertAlmostEqual(media_duration(output), 4.0, delta=0.4)
    def test_real_ffmpeg_render_creates_verified_vertical_mp4(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source.mp4"
            output = root / "clips" / "draft.mp4"
            subprocess.run([
                "ffmpeg", "-y", "-v", "error",
                "-f", "lavfi", "-i", "color=c=red:s=640x360:d=3",
                "-f", "lavfi", "-i", "sine=frequency=1000:duration=3",
                "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                "-c:a", "aac", str(source),
            ], check=True, timeout=60)
            result = render_authorized_clip(
                source, output, authorized=True,
                start_seconds=0.5, end_seconds=2.5,
                width=360, height=640,
            )
            self.assertTrue(output.is_file())
            self.assertEqual(result["resolution"], "360x640")
            self.assertEqual(result["status"], "draft_approval_required")
            self.assertFalse(result["published"])
            self.assertAlmostEqual(media_duration(output), 2.0, delta=0.35)


if __name__ == "__main__":
    unittest.main()
