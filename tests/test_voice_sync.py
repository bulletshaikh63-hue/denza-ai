import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from denza.voice_sync import VoiceSyncError, mux_voiceover


class VoiceSyncTests(unittest.TestCase):
    def test_muxes_voiceover_with_shortest_duration(self):
        with tempfile.TemporaryDirectory() as tmp:
            video, audio, output = Path(tmp)/"v.mp4", Path(tmp)/"a.mp3", Path(tmp)/"out.mp4"
            video.write_bytes(b"video")
            audio.write_bytes(b"audio")
            def run(command, **kwargs):
                output.write_bytes(b"muxed")
            with patch("denza.voice_sync.subprocess.run", side_effect=run) as mocked:
                self.assertEqual(mux_voiceover(video, audio, output), output)
                self.assertIn("-shortest", mocked.call_args.args[0])

    def test_requires_both_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(VoiceSyncError):
                mux_voiceover(Path(tmp)/"missing.mp4", Path(tmp)/"missing.mp3", Path(tmp)/"out.mp4")


if __name__ == "__main__":
    unittest.main()
