import tempfile
import unittest
from pathlib import Path

from denza.batch_upload import upload_owned_media_batch
from denza.media_storage import PrivateMediaStore


class BatchMediaUploadTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.store = PrivateMediaStore(self.root / "vault", max_bytes=8)

    def test_partial_failure_does_not_cancel_other_files(self):
        first = self.root / "first.mp4"
        second = self.root / "missing.mp4"
        third = self.root / "third.mp4"
        first.write_bytes(b"1234")
        third.write_bytes(b"123456789")
        result = upload_owned_media_batch(
            [first, second, third],
            selected_account_id="pageA",
            authorized=True,
            media_store=self.store,
            content_type="video/mp4",
        )
        self.assertEqual(result.status, "partial")
        self.assertEqual(len(result.items), 3)
        self.assertTrue(result.items[0].success)
        self.assertEqual(result.items[1].error, "source_not_found")
        self.assertEqual(result.items[2].error, "invalid_or_oversize")

    def test_all_success_and_all_failure_statuses(self):
        file_a = self.root / "a.mp4"
        file_b = self.root / "b.mp4"
        file_a.write_bytes(b"a")
        file_b.write_bytes(b"b")
        success = upload_owned_media_batch(
            [file_a, file_b], selected_account_id="pageA",
            authorized=True, media_store=self.store,
        )
        self.assertEqual(success.status, "complete")
        failure = upload_owned_media_batch(
            [self.root / "missing.mp4"], selected_account_id="pageA",
            authorized=True, media_store=self.store,
        )
        self.assertEqual(failure.status, "failed")

    def test_requires_authorization_and_enforces_batch_limit(self):
        file_a = self.root / "a.mp4"
        file_a.write_bytes(b"a")
        with self.assertRaises(PermissionError):
            upload_owned_media_batch(
                [file_a], selected_account_id="pageA",
                authorized=1, media_store=self.store,
            )
        with self.assertRaises(ValueError):
            upload_owned_media_batch(
                [file_a] * 21, selected_account_id="pageA",
                authorized=True, media_store=self.store,
            )
        with self.assertRaises(ValueError):
            upload_owned_media_batch(
                [], selected_account_id="pageA",
                authorized=True, media_store=self.store,
            )

    def test_rejects_cross_account_or_invalid_path_inputs(self):
        file_a = self.root / "a.mp4"
        file_a.write_bytes(b"a")
        with self.assertRaises(ValueError):
            upload_owned_media_batch(
                [file_a], selected_account_id="../other",
                authorized=True, media_store=self.store,
            )
        with self.assertRaises(ValueError):
            upload_owned_media_batch(
                [file_a, object()], selected_account_id="pageA",
                authorized=True, media_store=self.store,
            )


if __name__ == "__main__":
    unittest.main()
