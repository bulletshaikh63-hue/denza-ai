import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch

from denza.video_worker import VideoDownloadError, download_release_video


class VideoWorkerTests(unittest.TestCase):
    def test_rejects_untrusted_url_and_path(self):
        bad = [
            "http://github.com/a/b/releases/download/v1/a.mp4",
            "https://example.com/releases/download/v1/a.mp4",
            "https://github.com/a/b/archive/main.zip",
        ]
        for url in bad:
            with self.subTest(url=url), self.assertRaises(VideoDownloadError):
                download_release_video(url, "/tmp/denza-invalid.mp4")

    @patch("denza.video_worker.requests.get")
    def test_streams_public_release_asset_without_token(self, get):
        response = MagicMock()
        response.url = "https://release-assets.githubusercontent.com/file"
        response.headers = {"Content-Length": "4"}
        response.iter_content.return_value = [b"test"]
        response.__enter__.return_value = response
        get.return_value = response
        with TemporaryDirectory() as tmp:
            result = download_release_video(
                "https://github.com/acme/demo/releases/download/v1/input.mp4",
                Path(tmp) / "input.mp4",
                token="",
            )
            self.assertEqual(result.read_bytes(), b"test")
        get.assert_called_once()

    @patch.dict("os.environ", {"GITHUB_REPOSITORY": "acme/private-demo"})
    @patch("denza.video_worker.requests.get")
    def test_downloads_private_release_asset_with_workflow_token(self, get):
        release = MagicMock()
        release.json.return_value = {"assets": [{"id": 42, "name": "input.mp4"}]}
        release.raise_for_status.return_value = None
        asset = MagicMock()
        asset.url = "https://release-assets.githubusercontent.com/private-asset"
        asset.headers = {"Content-Length": "4"}
        asset.iter_content.return_value = [b"test"]
        asset.__enter__.return_value = asset
        get.side_effect = [release, asset]
        with TemporaryDirectory() as tmp:
            result = download_release_video(
                "https://github.com/acme/private-demo/releases/download/v1/input.mp4",
                Path(tmp) / "input.mp4",
                token="workflow-token",
            )
            self.assertEqual(result.read_bytes(), b"test")
        self.assertEqual(get.call_count, 2)
        self.assertIn("Bearer workflow-token", get.call_args_list[0].kwargs["headers"]["Authorization"])
        self.assertTrue(get.call_args_list[1].args[0].endswith("/releases/assets/42"))
        self.assertEqual(get.call_args_list[1].kwargs["headers"]["Accept"], "application/octet-stream")

    @patch.dict("os.environ", {"GITHUB_REPOSITORY": "acme/expected-repo"})
    def test_rejects_private_asset_from_another_repository_before_api_request(self):
        with patch("denza.video_worker.requests.get") as get:
            with self.assertRaises(VideoDownloadError):
                download_release_video(
                    "https://github.com/acme/other-repo/releases/download/v1/input.mp4",
                    "/tmp/denza-out-of-scope.mp4",
                    token="workflow-token",
                )
            get.assert_not_called()

    @patch.dict("os.environ", {"GITHUB_REPOSITORY": "acme/demo"})
    @patch("denza.video_worker.requests.get")
    def test_rejects_insecure_https_downgrade(self, get):
        release = MagicMock()
        release.json.return_value = {"assets": [{"id": 42, "name": "input.mp4"}]}
        release.raise_for_status.return_value = None
        response = MagicMock()
        response.url = "http://release-assets.githubusercontent.com/file"
        response.__enter__.return_value = response
        get.side_effect = [release, response]
        with TemporaryDirectory() as tmp:
            with self.assertRaises(VideoDownloadError):
                download_release_video(
                    "https://github.com/acme/demo/releases/download/v1/input.mp4",
                    Path(tmp) / "input.mp4",
                    token="workflow-token",
                )

    @patch.dict("os.environ", {"GITHUB_REPOSITORY": "acme/demo"})
    @patch("denza.video_worker.requests.get")
    def test_rejects_untrusted_redirect(self, get):
        release = MagicMock()
        release.json.return_value = {"assets": [{"id": 42, "name": "input.mp4"}]}
        release.raise_for_status.return_value = None
        response = MagicMock()
        response.url = "https://attacker.example/file"
        response.__enter__.return_value = response
        get.side_effect = [release, response]
        with TemporaryDirectory() as tmp:
            with self.assertRaises(VideoDownloadError):
                download_release_video(
                    "https://github.com/acme/demo/releases/download/v1/input.mp4",
                    Path(tmp) / "input.mp4",
                    token="workflow-token",
                )


if __name__ == "__main__":
    unittest.main()
