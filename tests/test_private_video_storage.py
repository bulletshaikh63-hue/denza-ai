import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from denza.publish import upload_release_asset


class PrivateVideoStorageTests(unittest.TestCase):
    def test_public_github_release_upload_is_disabled(self):
        with patch("denza.publish.http_session", side_effect=AssertionError("network must not be used")):
            self.assertIsNone(upload_release_asset(Path("private.mp4"), "job-1"))


if __name__ == "__main__":
    unittest.main()
