import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from denza.media_store import MediaAccessError, job_media_path, media_vault_root, open_job_media, store_job_media


class PrivateMediaStoreTests(unittest.TestCase):
    def test_uses_configured_private_mount_path(self):
        import os
        with tempfile.TemporaryDirectory() as tmp:
            configured = Path(tmp) / "durable-media"
            previous = os.environ.get("DENZA_MEDIA_ROOT")
            try:
                os.environ["DENZA_MEDIA_ROOT"] = str(configured)
                self.assertEqual(media_vault_root(Path(tmp) / "default"), configured.resolve())
            finally:
                if previous is None:
                    os.environ.pop("DENZA_MEDIA_ROOT", None)
                else:
                    os.environ["DENZA_MEDIA_ROOT"] = previous


    def test_job_media_path_uses_configured_mount(self):
        import os
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            configured = root / "mounted"
            previous = os.environ.get("DENZA_MEDIA_ROOT")
            try:
                os.environ["DENZA_MEDIA_ROOT"] = str(configured)
                path = job_media_path(root / "default", "job_42")
                self.assertEqual(path, configured.resolve() / "job_42" / "reel.mp4")
            finally:
                if previous is None:
                    os.environ.pop("DENZA_MEDIA_ROOT", None)
                else:
                    os.environ["DENZA_MEDIA_ROOT"] = previous

    def test_job_media_path_rejects_invalid_ids_and_symlinked_job_dirs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(ValueError):
                job_media_path(root / "vault", "../outside")
            vault = root / "vault"
            vault.mkdir()
            outside = root / "outside"
            outside.mkdir()
            try:
                (vault / "job_1").symlink_to(outside, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("Symlinks are unavailable on this runner")
            with self.assertRaises(MediaAccessError):
                job_media_path(vault, "job_1")

    def test_defaults_to_private_worker_directory(self):
        import os
        previous = os.environ.pop("DENZA_MEDIA_ROOT", None)
        try:
            with tempfile.TemporaryDirectory() as tmp:
                expected = Path(tmp) / "private_media"
                self.assertEqual(media_vault_root(expected), expected.resolve())
        finally:
            if previous is not None:
                os.environ["DENZA_MEDIA_ROOT"] = previous

    def test_stores_media_with_opaque_key_and_no_public_url(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "source.mp4"
            src.write_bytes(b"private-video")
            result = store_job_media(src, root / "vault", "job_123")
            self.assertEqual(result["media_key"], "jobs/job_123/reel.mp4")
            self.assertIsNone(result["public_url"])
            self.assertEqual(result["size_bytes"], len(b"private-video"))

    def test_requires_account_authorization_to_open(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "source.mp4"
            src.write_bytes(b"private-video")
            store_job_media(src, root / "vault", "job_123")
            with self.assertRaises(MediaAccessError):
                open_job_media(root / "vault", "job_123",
                               account_id="other", authorize=lambda account, job: False)
            path = open_job_media(root / "vault", "job_123",
                                  account_id="owner", authorize=lambda account, job: account == "owner")
            self.assertEqual(path.read_bytes(), b"private-video")

    def test_rejects_traversal_invalid_ids_and_missing_policy(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                store_job_media(Path(tmp), Path(tmp) / "vault", "../escape")
            with self.assertRaises(MediaAccessError):
                open_job_media(Path(tmp), "job", account_id="owner", authorize=lambda *_: None)

    def test_rejects_symlink_source_and_job_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "source.mp4"
            src.write_bytes(b"private")
            source_link = root / "source-link.mp4"
            job_dir = root / "vault" / "job_1"
            job_dir.parent.mkdir()
            try:
                source_link.symlink_to(src)
                with self.assertRaises(FileNotFoundError):
                    store_job_media(source_link, root / "vault2", "job_1")
                job_dir.symlink_to(root, target_is_directory=True)
                with self.assertRaises((MediaAccessError, FileExistsError)):
                    store_job_media(src, root / "vault", "job_1")
            except (OSError, NotImplementedError):
                self.skipTest("Symlinks are unavailable on this runner")

    def test_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "source.mp4"
            src.write_bytes(b"one")
            store_job_media(src, root / "vault", "job_1")
            src.write_bytes(b"two")
            with self.assertRaises(FileExistsError):
                store_job_media(src, root / "vault", "job_1")


if __name__ == "__main__":
    unittest.main()
