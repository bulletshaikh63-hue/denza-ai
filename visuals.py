import io
import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .sources import fetch_og_image
from .util import http_session, slugify


def _font(size: int):
    for p in [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
    ]:
        if Path(p).exists():
            return ImageFont.truetype(p, size=size)
    return ImageFont.load_default()


def make_graphic_card(label: str, scene_index: int, out_path: Path, width: int = 1080, height: int = 1920) -> Path:
    """Clean editorial dark motion-graphic canvas — fallback when stock media unavailable."""
    img = Image.new("RGB", (width, height), (13, 19, 31))
    d = ImageDraw.Draw(img)
    # subtle dot grid
    step = int(64 * width / 1080)
    for y in range(step // 2, height, step):
        for x in range(step // 2, width, step):
            d.ellipse((x - 2, y - 2, x + 2, y + 2), fill=(30, 41, 61))

    # Bold geometric accent shapes (brand blue family)
    blue = (0, 100, 230)
    accent_y = int(height * 0.20)
    d.rectangle((int(width * 0.08), accent_y, int(width * 0.16), accent_y + int(height * 0.015)), fill=blue)
    variant = scene_index % 3
    if variant == 0:
        d.polygon([(int(width * 0.62), 0), (width, 0), (width, int(height * 0.28))], fill=(19, 38, 72))
        d.polygon([(int(width * 0.76), 0), (width, 0), (width, int(height * 0.16))], fill=blue)
        ring_c = (int(width * 0.82), int(height * 0.34))
        d.ellipse((ring_c[0]-110, ring_c[1]-110, ring_c[0]+110, ring_c[1]+110), outline=(0, 153, 214), width=18)
    elif variant == 1:
        d.polygon([(0, int(height * 0.12)), (int(width * 0.34), 0), (width, 0), (0, int(height * 0.32))], fill=(16, 45, 88))
        d.rectangle((int(width * 0.78), int(height * 0.26), int(width * 0.94), int(height * 0.52)), fill=blue)
        d.rectangle((int(width * 0.85), int(height * 0.22), int(width * 0.96), int(height * 0.58)), outline=(0, 153, 214), width=10)
    else:
        d.polygon([(width, int(height * 0.08)), (width, int(height * 0.42)), (int(width * 0.55), int(height * 0.3))], fill=(18, 36, 68))
        d.ellipse((int(width * 0.64), int(height * 0.42), int(width * 0.98), int(height * 0.61)), outline=blue, width=22)

    # Giant faint index number
    f_big = _font(int(width * 0.46))
    idx_txt = f"{scene_index:02d}"
    d.text((int(width * 0.07), int(height * 0.24)), idx_txt, font=f_big, fill=(24, 35, 56))

    # Clean keyword label in middle-upper area (subtitles sit lower at MarginV)
    f_lbl = _font(int(width * 0.068))
    clean_label = (label or "INSIGHT").upper()
    words = clean_label.split()
    lines = []
    cur = ""
    for w in words:
        cand = (cur + " " + w).strip()
        if len(cand) > 14 and cur:
            lines.append(cur)
            cur = w
        else:
            cur = cand
    if cur:
        lines.append(cur)
    y = int(height * 0.43)
    for ln in lines[:3]:
        d.text((int(width * 0.08), y), ln, font=f_lbl, fill=(232, 238, 248))
        y += int(width * 0.095)
    d.rectangle((int(width * 0.08), y + 18, int(width * 0.32), y + 28), fill=blue)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, "JPEG", quality=92)
    return out_path


def _save_cover_image_bytes(content: bytes, out_path: Path, width: int, height: int) -> bool:
    try:
        im = Image.open(io.BytesIO(content)).convert("RGB")
        if im.width < 320 or im.height < 200:
            return False
        target_ratio = width / height
        ratio = im.width / im.height
        if ratio > target_ratio:
            nw = int(im.height * target_ratio)
            x = (im.width - nw) // 2
            im = im.crop((x, 0, x + nw, im.height))
        else:
            nh = int(im.width / target_ratio)
            y = (im.height - nh) // 2
            im = im.crop((0, y, im.width, y + nh))
        im = im.resize((width * 2, height * 2), Image.LANCZOS)
        im.save(out_path, "JPEG", quality=90)
        return True
    except Exception:
        return False


def fetch_pexels_video(query: str, out_path: Path) -> bool:
    key = os.environ.get("PEXELS_API_KEY", "").strip()
    if not key or not query:
        return False
    sess = http_session()
    try:
        r = sess.get(
            "https://api.pexels.com/videos/search",
            headers={"Authorization": key},
            params={"query": query[:80], "per_page": 5, "orientation": "portrait"},
            timeout=20,
        )
        if r.status_code != 200:
            return False
        videos = r.json().get("videos", [])
        for v in videos:
            files = v.get("video_files", [])
            candidates = [
                f for f in files
                if f.get("link") and (f.get("width") or 0) >= 640 and (f.get("height") or 0) <= 1920
            ] or [f for f in files if f.get("link")]
            candidates.sort(key=lambda f: (f.get("width") or 9999))
            if candidates:
                dl = candidates[0]["link"]
                vr = sess.get(dl, timeout=45)
                if vr.status_code == 200 and len(vr.content) > 30000:
                    Path(out_path).write_bytes(vr.content)
                    return True
    except Exception:
        pass
    return False


def resolve_scene_visual(scene: dict, scene_index: int, topic_info: dict, brain: dict, work_dir: Path, width: int, height: int) -> tuple:
    """Returns (media_path, kind) where kind is 'video' or 'image'."""
    work_dir.mkdir(parents=True, exist_ok=True)
    query = scene.get("visual_query") or scene.get("on_screen") or brain.get("niche", "technology")
    vid_path = work_dir / f"stock_{scene_index}_{slugify(query, 18)}.mp4"
    if fetch_pexels_video(query, vid_path):
        return vid_path, "video"

    # Try source image / og:image (cached per topic so we do not repeat same photo)
    img_url = topic_info.get("image") or ""
    if scene_index == 1 and not img_url:
        og = fetch_og_image(topic_info.get("url", ""))
        img_url = og or img_url
    if img_url:
        img_path = work_dir / f"source_{scene_index}.jpg"
        try:
            r = http_session().get(img_url, timeout=15)
            if r.status_code == 200 and _save_cover_image_bytes(r.content, img_path, width, height):
                return img_path, "image"
        except Exception:
            pass

    card = make_graphic_card(scene.get("on_screen") or "INSIGHT", scene_index, work_dir / f"card_{scene_index}.jpg", width, height)
    return card, "image"
