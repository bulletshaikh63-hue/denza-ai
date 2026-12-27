import subprocess
from pathlib import Path

from .page_brain import load_page_brain, validate_brain
from .tts import build_ass, synthesize_scene
from .util import media_duration, root_dir
from .visuals import resolve_scene_visual


_STYLE_KEYS = {
    "cut_style", "caption_font", "caption_color", "caption_size",
    "caption_position", "aspect_ratio", "music_volume_percent",
}


def resolve_render_style(brain: dict, project_root: Path | None = None):
    """Load a page-isolated style when page_id is selected, else validated inline style."""
    page_id = brain.get("page_id")
    if page_id:
        return load_page_brain(project_root or root_dir(), page_id)
    inline = {key: brain[key] for key in _STYLE_KEYS if key in brain}
    return validate_brain(inline) if inline else None


def apply_aspect_ratio(width: int, height: int, aspect_ratio: str) -> tuple[int, int]:
    """Fit the requested aspect ratio to the existing long/short resolution."""
    long_side, short_side = max(width, height), min(width, height)
    if aspect_ratio == "1:1":
        return short_side, short_side
    if aspect_ratio == "16:9":
        return long_side, short_side
    if aspect_ratio == "9:16":
        return short_side, long_side
    raise ValueError("unsupported aspect ratio")


def parse_resolution(res: str) -> tuple:
    try:
        w, h = str(res).lower().split("x")
        w, h = int(w), int(h)
        if w >= 360 and h >= 640:
            return w, h
    except Exception:
        pass
    return 720, 1280


def render_reel(script: dict, topic_info: dict, brain: dict, out_dir: Path) -> dict:
    out_dir = Path(out_dir)
    seg_dir = out_dir / "segments"
    seg_dir.mkdir(parents=True, exist_ok=True)
    width, height = parse_resolution(brain.get("resolution", "720x1280"))
    style = resolve_render_style(brain)
    if style is not None:
        width, height = apply_aspect_ratio(width, height, style["aspect_ratio"])
    voice = brain.get("voice", "en-IN-NeerjaNeural")
    rate = brain.get("voice_rate", "+8%")

    segment_files = []
    global_cues = []
    offset = 0.0

    for idx, scene in enumerate(script.get("scenes", [])):
        narration = scene.get("narration", "").strip()
        if not narration:
            continue
        mp3_path = seg_dir / f"voice_{idx:02d}.mp3"
        audio_dur, cues = synthesize_scene(narration, voice, rate, mp3_path)
        seg_dur = max(1.8, round(audio_dur + 0.28, 3))

        for (s, e, label) in cues:
            global_cues.append((offset + s, min(offset + seg_dur, offset + e), label))
        offset += seg_dur

        media_path, kind = resolve_scene_visual(scene, idx, topic_info, brain, seg_dir / "media", width, height)
        seg_mp4 = seg_dir / f"seg_{idx:02d}.mp4"

        if kind == "video":
            vf = (
                f"scale={width}:{height}:force_original_aspect_ratio=increase,"
                f"crop={width}:{height},fps=30,eq=brightness=-0.10:saturation=0.92,format=yuv420p"
            )
            cmd = [
                "ffmpeg", "-y", "-v", "error",
                "-stream_loop", "-1", "-i", str(media_path),
                "-i", str(mp3_path),
                "-map", "0:v:0", "-map", "1:a:0",
                "-vf", vf, "-af", "apad",
                "-t", f"{seg_dur:.3f}",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "25",
                "-r", "30", "-g", "60",
                "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2",
                str(seg_mp4),
            ]
        else:
            frames = int(round(seg_dur * 30))
            vf = (
                f"scale={width*2}:{height*2},"
                f"zoompan=z='min(zoom+0.0007,1.08)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={max(1, frames)}:s={width}x{height}:fps=30,"
                "eq=brightness=-0.06,format=yuv420p"
            )
            cmd = [
                "ffmpeg", "-y", "-v", "error",
                "-loop", "1", "-framerate", "30", "-i", str(media_path),
                "-i", str(mp3_path),
                "-map", "0:v:0", "-map", "1:a:0",
                "-vf", vf, "-af", "apad",
                "-t", f"{seg_dur:.3f}",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "25",
                "-r", "30", "-g", "60",
                "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2",
                str(seg_mp4),
            ]
        subprocess.run(cmd, check=True, timeout=240)
        segment_files.append(seg_mp4)

    concat_file = out_dir / "concat.txt"
    concat_file.write_text("".join(f"file '{str(p.resolve())}'\n" for p in segment_files), encoding="utf-8")

    # Compute exact concat duration from segment files
    seg_total = 0.0
    for p in segment_files:
        seg_total += media_duration(p)

    ass_path = out_dir / "subtitles.ass"
    build_ass(
        global_cues,
        seg_total,
        script.get("headline") or script.get("hook", "")[:42],
        brain.get("brand_name", "Denza"),
        ass_path,
        width,
        height,
        style=style,
    )

    ass_filter_path = str(ass_path.resolve()).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
    final_mp4 = out_dir / "reel.mp4"
    final_cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-f", "concat", "-safe", "0", "-i", str(concat_file),
        "-vf", f"ass='{ass_filter_path}'",
        "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "24",
        "-pix_fmt", "yuv420p", "-r", "30",
        "-c:a", "aac", "-b:a", "128k", "-ar", "48000",
        "-movflags", "+faststart",
        str(final_mp4),
    ]
    subprocess.run(final_cmd, check=True, timeout=420)

    cover = out_dir / "cover.jpg"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-ss", "0.6", "-i", str(final_mp4), "-frames:v", "1", "-q:v", "2", str(cover)],
        check=True,
        timeout=60,
    )
    duration = round(media_duration(final_mp4), 2)
    return {
        "video_path": str(final_mp4),
        "cover_path": str(cover),
        "duration_sec": duration,
        "resolution": f"{width}x{height}",
        "size_mb": round(final_mp4.stat().st_size / (1024 * 1024), 2),
    }
