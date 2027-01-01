"""Render original carousel drafts as local PNG slides and a ZIP archive.

This renderer creates static graphics only. It does not publish, upload, or fetch
third-party images.
"""
from __future__ import annotations

import hashlib
import json
import re
import zipfile
from urllib.parse import urlsplit
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

from .carousel import CarouselDraft


@dataclass(frozen=True)
class CarouselRenderResult:
    slide_paths: tuple[Path, ...]
    archive_path: Path
    manifest_path: Path
    width: int
    height: int


_THEMES = {
    "midnight": ((13, 22, 40), (245, 247, 250), (255, 198, 92), (31, 46, 69)),
    "paper": ((247, 243, 233), (34, 45, 48), (30, 102, 95), (232, 225, 210)),
    "mint": ((226, 244, 234), (24, 54, 43), (23, 119, 91), (205, 231, 215)),
}
_FONT_PATHS = {
    "regular": (
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ),
    "bold": (
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
    ),
}


def _font(size: int, *, bold: bool = False):
    for candidate in _FONT_PATHS["bold" if bold else "regular"]:
        if Path(candidate).is_file():
            try:
                return ImageFont.truetype(candidate, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def _wrap(draw: ImageDraw.ImageDraw, text: str, font, max_width: int) -> list[str]:
    words = text.split()
    if not words:
        return []
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if current and draw.textlength(candidate, font=font) > max_width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def _fit_lines(draw, text: str, *, max_width: int, max_lines: int, start_size: int, min_size: int, bold: bool):
    for size in range(start_size, min_size - 1, -2):
        font = _font(size, bold=bold)
        lines = _wrap(draw, text, font, max_width)
        if len(lines) <= max_lines:
            return font, lines
    font = _font(min_size, bold=bold)
    lines = _wrap(draw, text, font, max_width)
    return font, lines[:max_lines]


def _draw_slide(
    slide,
    *,
    index: int,
    total: int,
    brand_name: str,
    theme: str,
    width: int,
    height: int,
    slide_asset: dict | None = None,
) -> Image.Image:
    background, foreground, accent, panel = _THEMES[theme]
    image = Image.new("RGB", (width, height), background)
    draw = ImageDraw.Draw(image)

    margin = 76
    card = (margin, margin, width - margin, height - margin)
    draw.rounded_rectangle(card, radius=42, fill=panel)

    label_font = _font(25, bold=True)
    small_font = _font(24)
    draw.text((margin + 54, margin + 48), brand_name[:32].upper(), font=label_font, fill=accent)
    draw.text((width - margin - 170, margin + 48), f"{index:02d} / {total:02d}", font=small_font, fill=foreground)

    bar_x = margin + 54
    bar_y = margin + 104
    bar_width = width - (2 * margin) - 108
    draw.rounded_rectangle((bar_x, bar_y, bar_x + bar_width, bar_y + 9), radius=5, fill=background)
    draw.rounded_rectangle((bar_x, bar_y, bar_x + int(bar_width * index / total), bar_y + 9), radius=5, fill=accent)

    title_font, title_lines = _fit_lines(
        draw, slide.title, max_width=bar_width, max_lines=3,
        start_size=72, min_size=48, bold=True,
    )
    title_y = margin + 180
    title_spacing = int(title_font.size * 1.18)
    for line in title_lines:
        draw.text((bar_x, title_y), line, font=title_font, fill=foreground)
        title_y += title_spacing

    body_font, body_lines = _fit_lines(
        draw, slide.body, max_width=bar_width, max_lines=8,
        start_size=43, min_size=32, bold=False,
    )
    body_y = max(margin + 420, title_y + 54)
    body_spacing = int(body_font.size * 1.42)
    for line in body_lines:
        if body_y > height - margin - 240:
            break
        draw.text((bar_x, body_y), line, font=body_font, fill=foreground)
        body_y += body_spacing

    if slide_asset:
        asset_path = Path(slide_asset.get("path", ""))
        if not asset_path.is_file():
            raise ValueError("Registered carousel asset file is missing.")
        try:
            with Image.open(asset_path) as source:
                photo = ImageOps.fit(source.convert("RGB"), (bar_width, 112), method=Image.Resampling.LANCZOS)
        except (OSError, ValueError) as exc:
            raise ValueError("Registered carousel asset is not a supported image.") from exc
        image.paste(photo, (bar_x, height - margin - 214))
        credit = str(slide_asset.get("attribution") or ("Image: " + str(slide_asset.get("creator", "creator"))))[:100]
        credit_font = _font(16)
        draw.text((bar_x, height - margin - 92), credit, font=credit_font, fill=accent)
    elif slide.visual_hint:
        hint_y = height - margin - 170
        draw.rounded_rectangle(
            (bar_x, hint_y - 20, bar_x + bar_width, height - margin - 92),
            radius=22,
            fill=background,
        )
        hint_font, hint_lines = _fit_lines(
            draw, slide.visual_hint, max_width=bar_width - 40, max_lines=2,
            start_size=26, min_size=20, bold=False,
        )
        for line_index, line in enumerate(hint_lines):
            draw.text((bar_x + 20, hint_y + line_index * 34), line, font=hint_font, fill=foreground)

    footer = f"{brand_name[:32]}  •  Original draft"
    draw.text((bar_x, height - margin - 60), footer, font=small_font, fill=accent)
    return image


def _validate_slide_assets(slide_assets: dict, slide_count: int) -> dict[int, dict]:
    """Validate asset provenance, file identity and safe archive names before rendering."""
    allowed_licenses = {"owned", "licensed", "public_domain", "cc0", "cc_by", "cc_by_sa"}
    external_licenses = {"licensed", "public_domain", "cc0", "cc_by", "cc_by_sa"}
    if not isinstance(slide_assets, dict):
        raise ValueError("slide_assets must map slide numbers to rights-confirmed registry records")

    validated: dict[int, dict] = {}
    seen_ids: set[str] = set()
    for index, asset in slide_assets.items():
        if (isinstance(index, bool) or not isinstance(index, int)
                or not 1 <= index <= slide_count or not isinstance(asset, dict)):
            raise ValueError("slide_assets contains an invalid slide mapping")
        asset_id = asset.get("id")
        if not isinstance(asset_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", asset_id):
            raise ValueError("carousel asset id must use 1 to 80 safe letters, numbers, '_' or '-'")
        if asset_id in seen_ids:
            raise ValueError("carousel asset ids must be unique")
        seen_ids.add(asset_id)

        license_name = asset.get("license")
        if license_name not in allowed_licenses or asset.get("rights_confirmed") is not True:
            raise ValueError("carousel assets require an allowed license and explicit rights confirmation")
        path_value = asset.get("path")
        if not isinstance(path_value, (str, Path)) or not str(path_value).strip():
            raise ValueError("carousel asset path is required")
        source_path = Path(path_value).expanduser()
        if not source_path.is_file():
            raise ValueError("Registered carousel asset file is missing.")
        if source_path.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp"}:
            raise ValueError("Carousel assets must be PNG, JPG, JPEG or WebP images")

        creator = asset.get("creator")
        attribution = asset.get("attribution")
        if not isinstance(creator, str) or not creator.strip() or len(creator) > 160:
            raise ValueError("carousel asset creator must be identified")
        if not isinstance(attribution, str) or not attribution.strip() or len(attribution) > 300:
            raise ValueError("carousel asset attribution must be provided")
        source_url = asset.get("source_url", "")
        if not isinstance(source_url, str) or len(source_url) > 2048:
            raise ValueError("carousel asset source_url must be text up to 2048 characters")
        if license_name in external_licenses:
            parsed = urlsplit(source_url)
            if (parsed.scheme != "https" or not parsed.hostname or parsed.username
                    or parsed.password or parsed.fragment):
                raise ValueError("externally licensed carousel assets require a valid HTTPS source URL")
        elif source_url:
            parsed = urlsplit(source_url)
            if (parsed.scheme != "https" or not parsed.hostname or parsed.username
                    or parsed.password or parsed.fragment):
                raise ValueError("carousel asset source_url must be a valid HTTPS URL")

        digest = hashlib.sha256(source_path.read_bytes()).hexdigest()
        supplied_digest = asset.get("sha256")
        if supplied_digest and supplied_digest != digest:
            raise ValueError("carousel asset SHA-256 does not match the registered file")
        validated[index] = {**asset, "path": str(source_path), "sha256": digest}
    return validated


def render_carousel(
    draft: CarouselDraft,
    output_dir: str | Path,
    *,
    brand_name: str = "Denza",
    theme: str = "midnight",
    width: int = 1080,
    height: int = 1350,
    slide_assets: dict[int, dict] | None = None,
) -> CarouselRenderResult:
    """Render an approval-required text carousel to PNG files and one ZIP."""
    if not isinstance(draft, CarouselDraft) or draft.status != "approval_required":
        raise ValueError("An approval-required CarouselDraft is required")
    if theme not in _THEMES:
        raise ValueError("theme must be midnight, paper, or mint")
    if (isinstance(width, bool) or not isinstance(width, int)
            or isinstance(height, bool) or not isinstance(height, int)
            or not 600 <= width <= 2160 or not 600 <= height <= 2700):
        raise ValueError("render dimensions are outside the supported range")
    if not isinstance(brand_name, str) or not brand_name.strip() or len(brand_name) > 40:
        raise ValueError("brand_name must contain 1 to 40 characters")

    target = Path(output_dir).expanduser()
    target.mkdir(parents=True, exist_ok=True)
    if slide_assets is None:
        slide_assets = {}
    slide_assets = _validate_slide_assets(slide_assets, len(draft.slides))

    paths: list[Path] = []
    for index, slide in enumerate(draft.slides, start=1):
        image = _draw_slide(
            slide,
            index=index,
            total=len(draft.slides),
            brand_name=brand_name.strip(),
            theme=theme,
            width=width,
            height=height,
            slide_asset=slide_assets.get(index),
        )
        path = target / f"slide-{index:02d}.png"
        image.save(path, format="PNG", optimize=True)
        paths.append(path)

    manifest_path = target / "manifest.json"
    manifest = {
        "schema_version": 1,
        "status": draft.status,
        "topic": draft.topic,
        "brand_name": brand_name.strip(),
        "theme": theme,
        "resolution": {"width": width, "height": height},
        "slide_count": len(paths),
        "slides": [
            {
                "file": path.name,
                "title": draft.slides[index].title,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "asset": ({
                    "id": slide_assets[index + 1].get("id"),
                    "license": slide_assets[index + 1].get("license"),
                    "creator": slide_assets[index + 1].get("creator"),
                    "attribution": slide_assets[index + 1].get("attribution"),
                    "source_url": slide_assets[index + 1].get("source_url"),
                    "sha256": slide_assets[index + 1].get("sha256"),
                } if index + 1 in slide_assets else None),
            }
            for index, path in enumerate(paths)
        ],
    }
    canonical_manifest = json.dumps(manifest, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    manifest["manifest_sha256"] = hashlib.sha256(canonical_manifest.encode("utf-8")).hexdigest()
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    archive = target / "carousel.zip"
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
        for path in paths:
            bundle.write(path, arcname=path.name)
        archived_assets = set()
        for index, asset in slide_assets.items():
            source = Path(asset["path"])
            suffix = source.suffix.lower()
            asset_name = f"assets/slide-{index:02d}-{asset['id']}{suffix}"
            if asset_name not in archived_assets:
                bundle.write(source, arcname=asset_name)
                archived_assets.add(asset_name)
        bundle.write(manifest_path, arcname=manifest_path.name)
    return CarouselRenderResult(tuple(paths), archive, manifest_path, width, height)
