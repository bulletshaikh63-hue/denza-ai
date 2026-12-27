import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from denza.media_storage import PrivateMediaStore
from denza.clip_workflow import cut_style_duration_bounds
from denza.recording_clips import (
    RecordingMetadata,
    RecordingReferenceRegistry,
    StoredRecordingReference,
    create_recording_clip_drafts,
    persist_completed_recording,
    render_recording_clip_draft,
    restore_registered_recording,
    restore_stored_recording,
)


class RecordingClipTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.media = self.root / "completed-stream.mp4"
        self.media.write_bytes(b"authorized recording")
        self.store = PrivateMediaStore(self.root / "vault", max_bytes=1024)
        self.registry = RecordingReferenceRegistry(self.root / "vault" / "recordings.sqlite3")

    def tearDown(self):
        self.tmp.cleanup()

    def transcriber(self, _path):
        return [
            {"text":"Why", "start":0, "end":4},
            {"text":"does", "start":4, "end":8},
            {"text":"this", "start":8, "end":12},
            {"text":"matter?", "start":12, "end":16},
        ]

    def metadata(self, **changes):
        values = dict(recording_id="rec-1", owner_account_id="page-1",
                      status="completed", media_path=str(self.media), authorized=True)
        values.update(changes)
        return RecordingMetadata(**values)

    def make_batch(self):
        return create_recording_clip_drafts(
            self.metadata(), selected_account_id="page-1",
            transcriber=self.transcriber, provider_name="test-adapter",
            media_duration=16, min_duration=15, max_duration=30,
        )

    def test_persist_and_restore_recording_through_private_vault(self):
        reference = persist_completed_recording(
            self.metadata(), selected_account_id="page-1", media_store=self.store,
            reference_registry=self.registry
        )
        restored = restore_stored_recording(
            reference, selected_account_id="page-1", media_store=self.store,
            destination=self.root / "working" / "restored.mp4",
        )
        self.assertEqual(Path(restored.media_path).read_bytes(), self.media.read_bytes())
        self.assertEqual(restored.recording_id, "rec-1")
        self.assertEqual(restored.owner_account_id, "page-1")
        self.assertIs(restored.authorized, True)


    def test_restore_by_recording_id_uses_persistent_account_registry(self):
        persist_completed_recording(
            self.metadata(), selected_account_id="page-1", media_store=self.store,
            reference_registry=self.registry,
        )
        reopened_registry = RecordingReferenceRegistry(
            self.root / "vault" / "recordings.sqlite3"
        )
        restored = restore_registered_recording(
            "rec-1", selected_account_id="page-1", media_store=self.store,
            reference_registry=reopened_registry,
            destination=self.root / "by-id" / "recording.mp4",
        )
        self.assertEqual(Path(restored.media_path).read_bytes(), self.media.read_bytes())

    def test_vault_restore_rejects_cross_account_access(self):
        reference = persist_completed_recording(
            self.metadata(), selected_account_id="page-1", media_store=self.store,
            reference_registry=self.registry,
        )
        with self.assertRaises(PermissionError):
            restore_stored_recording(
                reference, selected_account_id="page-2", media_store=self.store,
                destination=self.root / "unauthorized.mp4",
            )
        self.assertFalse((self.root / "unauthorized.mp4").exists())

    def test_vault_persist_requires_explicit_owner_authorization(self):
        with self.assertRaises(PermissionError):
            persist_completed_recording(
                self.metadata(authorized=False), selected_account_id="page-1",
                media_store=self.store, reference_registry=self.registry,
            )
        self.assertFalse((self.root / "vault" / "page-1").exists())


    def test_registry_reopens_and_scopes_recording_reference_by_account(self):
        reference = persist_completed_recording(
            self.metadata(), selected_account_id="page-1", media_store=self.store,
            reference_registry=self.registry,
        )
        reopened = RecordingReferenceRegistry(self.root / "vault" / "recordings.sqlite3")
        stored = reopened.get("rec-1", selected_account_id="page-1")
        self.assertEqual(stored, reference)
        with self.assertRaises(KeyError):
            reopened.get("rec-1", selected_account_id="page-2")

    def test_registry_rejects_malformed_media_ids_and_digests(self):
        invalid_references = (
            StoredRecordingReference("rec-invalid-media", "page-1", "../outside", "a" * 64),
            StoredRecordingReference("rec-invalid-digest", "page-1", "a" * 32, "g" * 64),
            StoredRecordingReference("rec-short-digest", "page-1", "a" * 32, "a" * 63),
        )
        for reference in invalid_references:
            with self.subTest(reference=reference), self.assertRaises(ValueError):
                self.registry.put(reference, selected_account_id="page-1")

    def test_duplicate_recording_reference_rolls_back_new_media_blob(self):
        persist_completed_recording(
            self.metadata(), selected_account_id="page-1", media_store=self.store,
            reference_registry=self.registry,
        )
        account_dir = self.root / "vault" / "page-1"
        before = {p.name for p in account_dir.iterdir() if not p.name.startswith(".")}
        with self.assertRaises(Exception):
            persist_completed_recording(
                self.metadata(), selected_account_id="page-1", media_store=self.store,
                reference_registry=self.registry,
            )
        after = {p.name for p in account_dir.iterdir() if not p.name.startswith(".")}
        self.assertEqual(after, before)

    def test_creates_approval_only_drafts_for_completed_recording(self):
        batch = self.make_batch()
        self.assertEqual(batch.status, "approval_required")
        self.assertTrue(batch.candidates)

    def test_rejects_other_account_and_missing_authorization(self):
        with self.assertRaises(PermissionError):
            create_recording_clip_drafts(self.metadata(), selected_account_id="page-2",
                transcriber=self.transcriber, provider_name="test-adapter")
        with self.assertRaises(PermissionError):
            create_recording_clip_drafts(self.metadata(authorized=False), selected_account_id="page-1",
                transcriber=self.transcriber, provider_name="test-adapter")

    def test_rejects_recording_not_completed_or_missing_file(self):
        with self.assertRaises(ValueError):
            create_recording_clip_drafts(self.metadata(status="processing"), selected_account_id="page-1",
                transcriber=self.transcriber, provider_name="test-adapter")
        with self.assertRaises(FileNotFoundError):
            create_recording_clip_drafts(self.metadata(media_path=str(self.media.parent / "missing.mp4")),
                selected_account_id="page-1", transcriber=self.transcriber, provider_name="test-adapter")

    def test_rejects_empty_recording_id_and_unselected_account(self):
        with self.assertRaises(ValueError):
            create_recording_clip_drafts(self.metadata(recording_id=" "), selected_account_id="page-1",
                transcriber=self.transcriber, provider_name="test-adapter")
        with self.assertRaises(ValueError):
            create_recording_clip_drafts(self.metadata(), selected_account_id=" ",
                transcriber=self.transcriber, provider_name="test-adapter")

    def test_rejects_non_string_or_control_character_metadata(self):
        for field, value in (("recording_id", 123), ("owner_account_id", None),
                             ("status", True), ("media_path", 5),
                             ("recording_id", "rec\n1")):
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                create_recording_clip_drafts(self.metadata(**{field:value}),
                    selected_account_id="page-1", transcriber=self.transcriber,
                    provider_name="test-adapter")

    def test_rejects_oversized_metadata(self):
        with self.assertRaises(ValueError):
            create_recording_clip_drafts(self.metadata(recording_id="r" * 129),
                selected_account_id="page-1", transcriber=self.transcriber,
                provider_name="test-adapter")

    def test_recording_render_requires_literal_approval(self):
        with patch("denza.recording_clips.render_approved_candidate") as render:
            with self.assertRaises(PermissionError):
                render_recording_clip_draft(
                    self.metadata(), self.make_batch(), 0,
                    self.media.parent / "draft.mp4",
                    selected_account_id="page-1", approved=1,
                )
            render.assert_not_called()

    def test_recording_render_rechecks_account_ownership(self):
        with patch("denza.recording_clips.render_approved_candidate") as render:
            with self.assertRaises(PermissionError):
                render_recording_clip_draft(
                    self.metadata(), self.make_batch(), 0,
                    self.media.parent / "draft.mp4",
                    selected_account_id="another-page", approved=True,
                )
            render.assert_not_called()

    def test_recording_render_rejects_batch_from_another_source_file(self):
        other_media = self.media.parent / "different-recording.mp4"
        other_media.write_bytes(b"another authorized recording")
        other_recording = self.metadata(media_path=str(other_media))
        other_batch = create_recording_clip_drafts(
            other_recording, selected_account_id="page-1",
            transcriber=self.transcriber, provider_name="test-adapter",
            media_duration=16, min_duration=15, max_duration=30,
        )
        with patch("denza.recording_clips.render_approved_candidate") as render:
            with self.assertRaisesRegex(ValueError, "does not belong"):
                render_recording_clip_draft(
                    self.metadata(), other_batch, 0,
                    self.media.parent / "wrong-source.mp4",
                    selected_account_id="page-1", approved=True,
                )
            render.assert_not_called()

    def test_recording_render_rejects_changed_content_with_same_filename(self):
        batch = self.make_batch()
        original = self.media.read_bytes()
        self.media.write_bytes(original + b" changed")
        with patch("denza.recording_clips.render_approved_candidate") as render:
            with self.assertRaisesRegex(ValueError, "content does not match"):
                render_recording_clip_draft(
                    self.metadata(), batch, 0, self.media.parent / "draft.mp4",
                    selected_account_id="page-1", approved=True,
                )
            render.assert_not_called()

    def test_recording_batch_stores_sha256_digest(self):
        import hashlib
        batch = self.make_batch()
        self.assertEqual(batch.source_sha256, hashlib.sha256(self.media.read_bytes()).hexdigest())

    def test_recording_render_delegates_only_after_approval(self):
        batch = self.make_batch()
        expected = {"status": "draft_approval_required", "published": False}
        with patch("denza.recording_clips.render_approved_candidate", return_value=expected) as render:
            result = render_recording_clip_draft(
                self.metadata(), batch, 0, self.media.parent / "draft.mp4",
                selected_account_id="page-1", approved=True,
            )
        self.assertEqual(result, expected)
        self.assertEqual(render.call_args.args[0], self.media)
        self.assertIs(render.call_args.kwargs["approved"], True)


    def test_cut_style_selects_bounded_clip_windows(self):
        self.assertEqual(cut_style_duration_bounds("tight"), (10.0, 35.0))
        self.assertEqual(cut_style_duration_bounds("balanced"), (15.0, 60.0))
        self.assertEqual(cut_style_duration_bounds("relaxed"), (25.0, 90.0))
        for invalid in ("extreme", True, None):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    cut_style_duration_bounds(invalid)

    def test_recording_clip_drafts_forward_selected_cut_style(self):
        batch = self.make_batch()
        with patch("denza.recording_clips.create_clip_drafts", return_value=batch) as create:
            create_recording_clip_drafts(
                self.metadata(),
                selected_account_id="page-1",
                transcriber=None,
                provider_name="test",
                cut_style="tight",
            )
        self.assertEqual(create.call_args.kwargs["cut_style"], "tight")

if __name__ == "__main__":
    unittest.main()
