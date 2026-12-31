"""Rights-aware registry for user-supplied carousel image assets."""
from __future__ import annotations
import hashlib
import re
from pathlib import Path
from urllib.parse import urlsplit
from .util import load_json, save_json

_LICENSES = {"owned", "licensed", "public_domain", "cc0", "cc_by", "cc_by_sa"}
_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
_MAX_BYTES = 20 * 1024 * 1024

class CarouselAssetError(ValueError):
    pass

def _asset_id(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", value):
        raise CarouselAssetError("Asset ID must use letters, numbers, '_' or '-'.")
    return value

def validate_asset_record(root: str | Path, record: dict) -> dict:
    if not isinstance(record, dict):
        raise CarouselAssetError("Asset record must be an object.")
    asset_id = _asset_id(record.get("id"))
    relative = record.get("path")
    if not isinstance(relative, str) or not relative or len(relative) > 240:
        raise CarouselAssetError("Asset path is required.")
    base = Path(root).resolve()
    path = (base / relative).resolve()
    try:
        path.relative_to(base)
    except ValueError as exc:
        raise CarouselAssetError("Asset path must remain inside the Denza project.") from exc
    if path.suffix.lower() not in _EXTENSIONS or not path.is_file():
        raise CarouselAssetError("Asset must be an existing PNG, JPG or WebP file.")
    size = path.stat().st_size
    if size <= 0 or size > _MAX_BYTES:
        raise CarouselAssetError("Asset file must be between 1 byte and 20 MB.")
    license_type = record.get("license")
    if license_type not in _LICENSES:
        raise CarouselAssetError("Unsupported license. Non-commercial and unknown licenses are not accepted.")
    if record.get("rights_confirmed") is not True:
        raise CarouselAssetError("Confirm that you own the asset or have commercial-use rights.")
    creator = record.get("creator")
    if not isinstance(creator, str) or not creator.strip() or len(creator) > 160:
        raise CarouselAssetError("Creator/owner name is required.")
    source_url = record.get("source_url", "")
    if not isinstance(source_url, str) or len(source_url) > 2048:
        raise CarouselAssetError("Source URL must be text up to 2048 characters.")
    if source_url:
        try:
            parsed = urlsplit(source_url)
            valid_port = parsed.port is None or 1 <= parsed.port <= 65535
        except ValueError as exc:
            raise CarouselAssetError("Source URL must be a valid HTTPS URL.") from exc
        if (parsed.scheme.lower() != "https" or not parsed.hostname or parsed.username
                or parsed.password or parsed.fragment or not valid_port
                or any(ord(char) < 32 for char in source_url)):
            raise CarouselAssetError("Source URL must be a valid HTTPS URL without credentials or fragments.")
    if license_type in {"licensed", "cc_by", "cc_by_sa"} and not source_url:
        raise CarouselAssetError("A source URL is required for licensed and attribution-required assets.")
    attribution = record.get("attribution", "")
    if license_type in {"licensed", "cc_by", "cc_by_sa"}:
        if not isinstance(attribution, str) or not attribution.strip() or len(attribution) > 300:
            raise CarouselAssetError("Attribution text is required for this license.")
    elif attribution and (not isinstance(attribution, str) or len(attribution) > 300):
        raise CarouselAssetError("Attribution must be text up to 300 characters.")
    return {
        "id": asset_id, "path": str(path.relative_to(base)), "license": license_type,
        "creator": creator.strip(), "source_url": source_url, "attribution": str(attribution).strip(),
        "rights_confirmed": True, "commercial_use": True, "file_size": size,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }

def registry_path(root: str | Path) -> Path:
    return Path(root) / "data" / "carousel_assets.json"

def list_carousel_assets(root: str | Path) -> list[dict]:
    data = load_json(registry_path(root), {"assets": []})
    assets = data.get("assets", []) if isinstance(data, dict) else []
    return [validate_asset_record(root, item) for item in assets if isinstance(item, dict)]

def register_carousel_asset(root: str | Path, record: dict) -> dict:
    validated = validate_asset_record(root, record)
    assets = list_carousel_assets(root)
    if any(item["id"] == validated["id"] for item in assets):
        raise CarouselAssetError("Asset ID already exists.")
    assets.append(validated)
    save_json(registry_path(root), {"assets": assets})
    return validated

def get_carousel_asset(root: str | Path, asset_id: str) -> dict:
    wanted = _asset_id(asset_id)
    for asset in list_carousel_assets(root):
        if asset["id"] == wanted:
            return asset
    raise CarouselAssetError("Carousel asset was not found in the rights registry.")
