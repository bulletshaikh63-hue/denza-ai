import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch
from denza.video_worker import VideoDownloadError, download_release_audio


class ReleaseAudioTests(unittest.TestCase):
    @patch("denza.video_worker.requests.get")
    def test_downloads_allowlisted_release_audio(self, get):
        response = MagicMock()
        response.url = "https://release-assets.githubusercontent.com/audio"
        response.status_code = 200
        response.headers = {"Content-Length": "4"}
        response.iter_content.return_value = [b"test"]
        response.__enter__.return_value = response
        get.return_value = response
        with tempfile.TemporaryDirectory() as tmp:
            target = download_release_audio(
                "https://github.com/acme/demo/releases/download/v1/voice.mp3",
                Path(tmp) / "voice.mp3",
            )
            self.assertEqual(target.read_bytes(), b"test")

    @patch("denza.video_worker.requests.get")
    def test_rejects_video_extension_as_audio(self, get):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(VideoDownloadError):
                download_release_audio(
                    "https://github.com/acme/demo/releases/download/v1/source.mp4",
                    Path(tmp) / "voice.mp3",
                )
        get.assert_not_called()


if __name__ == "__main__":
    unittest.main()
