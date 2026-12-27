import tempfile
import unittest
from pathlib import Path

from denza.page_brain import save_page_brain
from denza.render import apply_aspect_ratio, resolve_render_style
from denza.tts import build_ass


class RenderPageStyleTests(unittest.TestCase):
    def test_resolves_style_from_selected_page_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            save_page_brain(tmp, "pageA", {"caption_font": "mono", "caption_color": "#12ABEF"})
            save_page_brain(tmp, "pageB", {"caption_font": "serif", "caption_color": "#AA5500"})
            style_a = resolve_render_style({"page_id": "pageA"}, Path(tmp))
            style_b = resolve_render_style({"page_id": "pageB"}, Path(tmp))
            self.assertEqual(style_a["caption_font"], "mono")
            self.assertEqual(style_a["caption_color"], "#12ABEF")
            self.assertEqual(style_b["caption_font"], "serif")
            self.assertEqual(style_b["caption_color"], "#AA5500")

    def test_inline_style_is_validated_and_default_brain_keeps_legacy_style(self):
        self.assertIsNone(resolve_render_style({"resolution": "720x1280"}))
        style = resolve_render_style({"caption_size": "large"})
        self.assertEqual(style["caption_size"], "large")
        with self.assertRaises(ValueError):
            resolve_render_style({"caption_color": "not-a-color"})

    def test_aspect_ratio_preserves_long_and_short_resolution(self):
        self.assertEqual(apply_aspect_ratio(720, 1280, "9:16"), (720, 1280))
        self.assertEqual(apply_aspect_ratio(720, 1280, "1:1"), (720, 720))
        self.assertEqual(apply_aspect_ratio(720, 1280, "16:9"), (1280, 720))
        with self.assertRaises(ValueError):
            apply_aspect_ratio(720, 1280, "4:3")

    def test_ass_uses_page_font_color_size_and_position(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "captions.ass"
            build_ass(
                [(0.2, 1.5, "A sample caption")],
                4.0,
                "A short headline",
                "Denza",
                target,
                style={
                    "caption_font": "mono",
                    "caption_color": "#12ABEF",
                    "caption_size": "large",
                    "caption_position": "top",
                },
            )
            content = target.read_text(encoding="utf-8")
            self.assertIn("Style: Main,DejaVu Sans Mono,50,&H00EFAB12", content)
            self.assertIn(",8,56,56,360,1", content)


if __name__ == "__main__":
    unittest.main()
