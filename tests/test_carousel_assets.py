import tempfile
import unittest
from pathlib import Path
from PIL import Image
from denza.carousel_assets import (
    CarouselAssetError, get_carousel_asset, register_carousel_asset, validate_asset_record,
)

class CarouselAssetTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "assets" / "carousel").mkdir(parents=True)
        Image.new("RGB", (32, 32), (20, 80, 120)).save(self.root / "assets" / "carousel" / "owned.png")

    def tearDown(self):
        self.tmp.cleanup()

    def record(self, **updates):
        record = {
            "id": "asset_one", "path": "assets/carousel/owned.png",
            "license": "owned", "creator": "Denza Studio",
            "rights_confirmed": True, "attribution": "Original artwork by Denza Studio",
        }
        record.update(updates)
        return record

    def test_registers_and_reloads_owned_asset_with_hash(self):
        saved = register_carousel_asset(self.root, self.record())
        loaded = get_carousel_asset(self.root, "asset_one")
        self.assertEqual(saved["sha256"], loaded["sha256"])
        self.assertTrue(loaded["commercial_use"])
        self.assertEqual(loaded["license"], "owned")

    def test_requires_rights_confirmation_and_commercial_license(self):
        with self.assertRaises(CarouselAssetError):
            validate_asset_record(self.root, self.record(rights_confirmed=False))
        with self.assertRaises(CarouselAssetError):
            validate_asset_record(self.root, self.record(license="cc_by_nc"))
        with self.assertRaises(CarouselAssetError):
            validate_asset_record(self.root, self.record(license="licensed", source_url=""))

    def test_source_url_requires_strict_https_provenance(self):
        for source_url in (
            "http://example.org/photo",
            "https://user:pass@example.org/photo",
            "https://example.org:99999/photo",
            "https://example.org/photo#fragment",
            "javascript:alert(1)",
            123,
            "https://example.org/" + "x" * 2050,
        ):
            with self.subTest(source_url=source_url), self.assertRaises(CarouselAssetError):
                validate_asset_record(self.root, self.record(
                    license="cc_by", source_url=source_url,
                    attribution="Photo by creator, CC BY",
                ))

    def test_rejects_path_escape_and_duplicate_id(self):
        with self.assertRaises(CarouselAssetError):
            validate_asset_record(self.root, self.record(path="../owned.png"))
        register_carousel_asset(self.root, self.record())
        with self.assertRaises(CarouselAssetError):
            register_carousel_asset(self.root, self.record())

if __name__ == "__main__":
    unittest.main()
