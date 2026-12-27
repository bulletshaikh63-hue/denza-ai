import subprocess
from pathlib import Path

from .tts import build_ass, synthesize_scene
from .util import media_duration
from .visuals import resolve_scene_visual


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
    voice = brain.get("voice", "en-IN-NeerjaNeural")
    rate = brain.get("voice_rate", "+8%")

    segment_files = []
    media_credits = []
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

        media_path, kind, attribution = resolve_scene_visual(scene, idx, topic_info, brain, seg_dir / "media", width, height)
        media_credits.append({"scene": idx + 1, "kind": kind, "query": scene.get("visual_query") or scene.get("on_screen", ""), "attribution": attribution})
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

    max_graphics = int(brain.get("max_graphic_scenes", 0))
    graphic_count = sum(1 for item in media_credits if item["kind"] == "graphic")
    if graphic_count > max_graphics:
        raise RuntimeError(
            f"Only {len(media_credits) - graphic_count}/{len(media_credits)} scenes got real footage/photos. "
            "Refusing to deliver a graphic-card-only reel; improve visual queries or media availability."
        )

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
    )

    ass_filter_path = str(ass_path.resolve()).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
    final_mp4 = out_dir / "reel.mp4"
    music_path = Path(brain.get("background_music_path") or "assets/music/overdrive-signal-lost.mp3")
    has_music = music_path.is_file()
    if brain.get("require_background_music", True) and not has_music:
        raise RuntimeError(
            f"Background music asset missing: {music_path}. "
            "The cloud workflow must download the licensed CC0 music asset before rendering."
        )

    final_cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-f", "concat", "-safe", "0", "-i", str(concat_file),
    ]
    if has_music:
        final_cmd += [
            "-stream_loop", "-1", "-i", str(music_path),
            "-filter_complex",
            "[0:a]volume=1.0[voice];"
            "[1:a]volume=0.13,afade=t=in:st=0:d=1.2[bgm];"
            "[voice][bgm]amix=inputs=2:duration=first:dropout_transition=2,"
            "loudnorm=I=-16:TP=-1.5:LRA=11[aout]",
            "-map", "0:v:0", "-map", "[aout]",
        ]
    else:
        final_cmd += ["-vf", f"ass='{ass_filter_path}'", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11"]
    if has_music:
        final_cmd += ["-vf", f"ass='{ass_filter_path}'"]
    final_cmd += [
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "24",
        "-pix_fmt", "yuv420p", "-r", "30",
        "-c:a", "aac", "-b:a", "160k", "-ar", "48000",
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
    credits_path = out_dir / "media_credits.json"
    credits_path.write_text(__import__("json").dumps({"visuals": media_credits, "background_music": {"title": "Overdrive Signal Lost", "artist": "AERIS MUSIC", "license": "CC0 1.0", "source": "https://github.com/farmmer938-lgtm/aeris-cc0-music"} if has_music else None}, ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        "video_path": str(final_mp4),
        "cover_path": str(cover),
        "duration_sec": duration,
        "resolution": f"{width}x{height}",
        "size_mb": round(final_mp4.stat().st_size / (1024 * 1024), 2),
        "background_music": has_music,
        "media_credits_path": str(credits_path),
        "visual_coverage": round(sum(1 for item in media_credits if item["kind"] in ("video", "image")) / max(1, len(media_credits)), 2),
    }
