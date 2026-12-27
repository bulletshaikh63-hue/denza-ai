import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from denza.media_storage import PrivateMediaStore, _parse_max_bytes


class PrivateMediaStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.store = PrivateMediaStore(self.root / "private", max_bytes=32)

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
        reopened = PrivateMediaStore(self.root / "private", max_bytes=32)
        self.assertEqual(reopened.get("acct_one", item["id"])[0], b"persistent")

    def test_put_fsyncs_file_contents_and_directory_entries(self):
        with patch("denza.media_storage.os.fsync", wraps=os.fsync) as sync:
            item = self.store.put("acct_one", b"durable")
        self.assertGreaterEqual(sync.call_count, 4)
        account_dir = self.root / "private" / "acct_one"
        self.assertEqual({path.name for path in account_dir.iterdir()}, {item["id"], item["id"] + ".json"})

    def test_open_verified_streams_and_rejects_tampered_blob(self):
        item = self.store.put("acct_one", b"streamed-private-video")
        handle, metadata = self.store.open_verified("acct_one", item["id"])
        self.addCleanup(handle.close)
        self.assertEqual(metadata["size"], len(b"streamed-private-video"))
        blob = self.root / "private" / "acct_one" / item["id"]
        # Mutating the vault after open_verified returns must not alter the
        # already-verified response snapshot.
        blob.write_bytes(b"tampered")
        self.assertEqual(handle.read(), b"streamed-private-video")
        with self.assertRaises(OSError):
            self.store.open_verified("acct_one", item["id"])

    def test_open_verified_rejects_malformed_metadata(self):
        item = self.store.put("acct_one", b"metadata-check")
        metadata_path = self.root / "private" / "acct_one" / (item["id"] + ".json")
        import json
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        metadata["content_type"] = "video/mp4\\r\\nX-Injected: yes"
        metadata_path.write_text(json.dumps(metadata), encoding="utf-8")
        with self.assertRaises(OSError):
            self.store.open_verified("acct_one", item["id"])

    def test_detects_tampered_persisted_blob(self):
        item = self.store.put("acct_one", b"original")
        blob = self.root / "private" / "acct_one" / item["id"]
        blob.write_bytes(b"tampered")
        with self.assertRaises(OSError):
            self.store.get("acct_one", item["id"])

    def test_put_file_streams_source_and_materializes_verified_copy(self):
        source = self.root / "source.mp4"
        source.write_bytes(b"video-content")
        item = self.store.put_file("acct_one", source, filename=r"..\\clip.mp4", content_type="video/mp4")
        self.assertEqual(item["size"], len(b"video-content"))
        self.assertEqual(item["filename"], "clip.mp4")
        destination = self.root / "work" / "restored.mp4"
        restored = self.store.materialize_to_path("acct_one", item["id"], destination)
        self.assertEqual(destination.read_bytes(), b"video-content")
        self.assertEqual(restored["sha256"], item["sha256"])
        self.assertEqual(restored["materialized_path"], str(destination))

    def test_put_file_rejects_oversize_and_leaves_no_partial_entries(self):
        source = self.root / "large.mp4"
        source.write_bytes(b"x" * 33)
        with self.assertRaises(ValueError):
            self.store.put_file("acct_one", source)
        account_dir = self.root / "private" / "acct_one"
        self.assertEqual(list(account_dir.iterdir()), [])

    def test_materialize_rejects_wrong_account_and_corrupt_content(self):
        source = self.root / "source.mp4"
        source.write_bytes(b"safe")
        item = self.store.put_file("acct_one", source)
        with self.assertRaises(KeyError):
            self.store.materialize_to_path("acct_two", item["id"], self.root / "wrong.mp4")
        blob = self.root / "private" / "acct_one" / item["id"]
        blob.write_bytes(b"evil")
        target = self.root / "corrupt.mp4"
        with self.assertRaises(OSError):
            self.store.materialize_to_path("acct_one", item["id"], target)
        self.assertFalse(target.exists())


    def test_put_file_closes_temp_descriptor_when_source_open_fails(self):
        source = self.root / "unreadable.mp4"
        source.write_bytes(b"content")
        real_mkstemp = tempfile.mkstemp
        captured = []

        def capture_mkstemp(*args, **kwargs):
            result = real_mkstemp(*args, **kwargs)
            captured.append(result[0])
            return result

        original_open = Path.open

        def fail_source_open(path, *args, **kwargs):
            if path == source:
                raise OSError("simulated source open failure")
            return original_open(path, *args, **kwargs)

        with patch("denza.media_storage.tempfile.mkstemp", side_effect=capture_mkstemp):
            with patch.object(Path, "open", fail_source_open):
                with self.assertRaises(OSError):
                    self.store.put_file("acct_one", source)
        self.assertEqual(len(captured), 1)
        with self.assertRaises(OSError):
            os.fstat(captured[0])

    def test_materialize_closes_temp_descriptor_when_blob_open_fails(self):
        source = self.root / "stored.mp4"
        source.write_bytes(b"content")
        item = self.store.put_file("acct_one", source)
        blob = self.root / "private" / "acct_one" / item["id"]
        blob.unlink()
        real_mkstemp = tempfile.mkstemp
        captured = []

        def capture_mkstemp(*args, **kwargs):
            result = real_mkstemp(*args, **kwargs)
            captured.append(result[0])
            return result

        original_open = Path.open

        def fail_blob_open(path, *args, **kwargs):
            if path == blob:
                raise OSError("simulated vault blob open failure")
            return original_open(path, *args, **kwargs)

        with patch("denza.media_storage.tempfile.mkstemp", side_effect=capture_mkstemp):
            with patch.object(Path, "open", fail_blob_open):
                with self.assertRaises(OSError):
                    self.store.materialize_to_path("acct_one", item["id"], self.root / "restored.mp4")
        self.assertEqual(len(captured), 1)
        with self.assertRaises(OSError):
            os.fstat(captured[0])

    def test_max_bytes_configuration_requires_positive_decimal_integer(self):
        self.assertEqual(_parse_max_bytes("250"), 250)
        for invalid in ("", "0", "-1", "+1", " 10", "10 ", "1.5", "1e3", "10x"):
            with self.subTest(value=invalid):
                with self.assertRaises(ValueError):
                    _parse_max_bytes(invalid)

    def test_constructor_rejects_coercive_or_non_positive_limits(self):
        for invalid in (True, False, 1.5, "32", 0, -1):
            with self.subTest(value=invalid):
                with self.assertRaises(ValueError):
                    PrivateMediaStore(self.root / "invalid", max_bytes=invalid)

if __name__ == "__main__":
    unittest.main()
