import hashlib
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from PIL import Image

from denza.carousel import CarouselSlide, CarouselDraft
from denza.carousel_renderer import render_carousel


class CarouselRendererTests(unittest.TestCase):
    def make_draft(self):
        return CarouselDraft(
            topic="Science basics",
            slides=(
                CarouselSlide("Start with a question", "A short original explanation for the first slide.", "Use a simple question-mark graphic."),
                CarouselSlide("Explain the idea", "Break the idea into one clear and useful point."),
                CarouselSlide("End with a takeaway", "Summarize the lesson in fresh wording."),
            ),
        )

    def test_renders_png_slides_and_zip_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = render_carousel(self.make_draft(), tmp, theme="paper")
            self.assertEqual(len(result.slide_paths), 3)
            self.assertTrue(result.archive_path.is_file())
            self.assertTrue(result.manifest_path.is_file())
            manifest = json.loads(result.manifest_path.read_text(encoding="utf-8"))
            self.assertEqual(manifest["status"], "approval_required")
            self.assertEqual(manifest["topic"], "Science basics")
            self.assertEqual(manifest["theme"], "paper")
            self.assertEqual(manifest["slide_count"], 3)
            self.assertEqual(manifest["resolution"], {"width": 1080, "height": 1350})
            expected_manifest_hash = manifest.pop("manifest_sha256")
            canonical = json.dumps(manifest, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
            self.assertEqual(expected_manifest_hash, hashlib.sha256(canonical.encode("utf-8")).hexdigest())
            manifest["manifest_sha256"] = expected_manifest_hash
            self.assertEqual(
                manifest["slides"][0]["sha256"],
                hashlib.sha256(result.slide_paths[0].read_bytes()).hexdigest(),
            )
            for path in result.slide_paths:
                with Image.open(path) as image:
                    self.assertEqual(image.size, (1080, 1350))
                    self.assertEqual(image.format, "PNG")
            with zipfile.ZipFile(result.archive_path) as archive:
                self.assertEqual(len(archive.namelist()), 4)
                self.assertEqual(archive.namelist()[0], "slide-01.png")
                self.assertIn("manifest.json", archive.namelist())
                archived_manifest = json.loads(archive.read("manifest.json"))
                self.assertEqual(archived_manifest["slide_count"], 3)

    def test_rejects_invalid_draft_theme_dimensions_and_brand(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                render_carousel(object(), tmp)
            with self.assertRaises(ValueError):
                render_carousel(self.make_draft(), tmp, theme="unknown")
            with self.assertRaises(ValueError):
                render_carousel(self.make_draft(), tmp, width=True)
            with self.assertRaises(ValueError):
                render_carousel(self.make_draft(), tmp, height=500)
            with self.assertRaises(ValueError):
                render_carousel(self.make_draft(), tmp, brand_name="")

    def test_embeds_rights_cleared_image_and_attribution_in_manifest_and_zip(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            asset_path = root / "owned.png"
            Image.new("RGB", (64, 48), (30, 90, 120)).save(asset_path)
            asset = {
                "id": "owned_photo", "path": str(asset_path), "license": "owned",
                "creator": "Denza Studio", "attribution": "Original photo by Denza Studio",
                "source_url": "", "rights_confirmed": True,
                "sha256": hashlib.sha256(asset_path.read_bytes()).hexdigest(),
            }
            result = render_carousel(self.make_draft(), root / "rendered", slide_assets={1: asset})
            manifest = json.loads(result.manifest_path.read_text(encoding="utf-8"))
            self.assertEqual(manifest["slides"][0]["asset"]["license"], "owned")
            self.assertEqual(manifest["slides"][0]["asset"]["attribution"], "Original photo by Denza Studio")
            with zipfile.ZipFile(result.archive_path) as archive:
                self.assertIn("assets/slide-01-owned_photo.png", archive.namelist())

    def test_rejects_unsafe_asset_ids_and_missing_attribution(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            asset_path = root / "owned.png"
            Image.new("RGB", (64, 48), (30, 90, 120)).save(asset_path)
            base = {
                "id": "owned_photo", "path": str(asset_path), "license": "owned",
                "creator": "Denza Studio", "attribution": "Original photo by Denza Studio",
                "source_url": "", "rights_confirmed": True,
            }
            for changes in (
                {"id": "../outside"},
                {"attribution": ""},
                {"creator": ""},
            ):
                with self.subTest(changes=changes), self.assertRaises(ValueError):
                    render_carousel(self.make_draft(), root / "rendered", slide_assets={1: {**base, **changes}})

    def test_external_assets_require_https_provenance_and_matching_digest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            asset_path = root / "licensed.webp"
            Image.new("RGB", (64, 48), (30, 90, 120)).save(asset_path, format="WEBP")
            base = {
                "id": "licensed_photo", "path": str(asset_path), "license": "cc_by",
                "creator": "Example Creator", "attribution": "Photo by Example Creator, CC BY",
                "source_url": "https://example.org/photo", "rights_confirmed": True,
            }
            for changes in (
                {"source_url": "http://example.org/photo"},
                {"source_url": "https://user:pass@example.org/photo"},
                {"sha256": "0" * 64},
            ):
                with self.subTest(changes=changes), self.assertRaises(ValueError):
                    render_carousel(self.make_draft(), root / "rendered", slide_assets={1: {**base, **changes}})

    def test_rejects_duplicate_asset_ids_and_unsupported_image_extensions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = root / "first.png"
            second = root / "second.gif"
            Image.new("RGB", (32, 32)).save(first)
            second.write_bytes(b"not an image")
            base = {
                "id": "same_id", "path": str(first), "license": "owned",
                "creator": "Denza Studio", "attribution": "Original photo by Denza Studio",
                "source_url": "", "rights_confirmed": True,
            }
            duplicate = {**base, "path": str(root / "copy.png")}
            Image.new("RGB", (32, 32)).save(duplicate["path"])
            with self.assertRaises(ValueError):
                render_carousel(self.make_draft(), root / "rendered", slide_assets={1: base, 2: duplicate})
            with self.assertRaises(ValueError):
                render_carousel(self.make_draft(), root / "rendered", slide_assets={1: {**base, "path": str(second)}})

    def test_refuses_non_approval_required_draft(self):
        draft = self.make_draft()
        invalid = CarouselDraft(topic=draft.topic, slides=draft.slides, status="approved")
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                render_carousel(invalid, tmp)


if __name__ == "__main__":
    unittest.main()
