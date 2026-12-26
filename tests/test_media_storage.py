import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from denza.media_storage import PrivateMediaStore


class PrivateMediaStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = PrivateMediaStore(Path(self.tmp.name) / "private", max_bytes=32)

    def tearDown(self):
        self.tmp.cleanup()

    def test_round_trip_is_account_scoped_and_integrity_checked(self):
        item = self.store.put("acct_one", b"private-video", filename="../clip.mp4", content_type="video/mp4")
        data, meta = self.store.get("acct_one", item["id"])
        self.assertEqual(data, b"private-video")
        self.assertEqual(meta["filename"], "clip.mp4")
        self.assertTrue(meta["private"])
        with self.assertRaises(KeyError):
            self.store.get("acct_two", item["id"])

    def test_delete_is_idempotent(self):
        item = self.store.put("acct_one", b"x")
        self.assertTrue(self.store.delete("acct_one", item["id"]))
        self.assertFalse(self.store.delete("acct_one", item["id"]))

    def test_rejects_invalid_account_and_oversize_payload(self):
        with self.assertRaises(ValueError):
            self.store.put("../other", b"x")
        with self.assertRaises(ValueError):
            self.store.put("acct_one", b"x" * 33)

    def test_storage_survives_new_store_instance(self):
        item = self.store.put("acct_one", b"persistent")
        reopened = PrivateMediaStore(Path(self.tmp.name) / "private", max_bytes=32)
        self.assertEqual(reopened.get("acct_one", item["id"])[0], b"persistent")

    def test_put_fsyncs_file_contents_and_directory_entries(self):
        with patch("denza.media_storage.os.fsync", wraps=os.fsync) as sync:
            item = self.store.put("acct_one", b"durable")
        self.assertGreaterEqual(sync.call_count, 4)
        account_dir = Path(self.tmp.name) / "private" / "acct_one"
        self.assertEqual(
            {path.name for path in account_dir.iterdir()},
            {item["id"], item["id"] + ".json"},
        )

    def test_detects_tampered_persisted_blob(self):
        item = self.store.put("acct_one", b"original")
        blob = Path(self.tmp.name) / "private" / "acct_one" / item["id"]
        blob.write_bytes(b"tampered")
        with self.assertRaises(OSError):
            self.store.get("acct_one", item["id"])


if __name__ == "__main__":
    unittest.main()
