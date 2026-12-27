import asyncio
import os
import re
import textwrap
from pathlib import Path


from .util import http_session, media_duration


def _split_chunks(words: list, max_words: int = 4, max_chars: int = 30) -> list:
    groups = []
    cur = []
    for w in words:
        test = cur + [w]
        if cur and (len(test) > max_words or len(" ".join(test)) > max_chars):
            groups.append(cur)
            cur = [w]
        else:
            cur = test
    if cur:
        groups.append(cur)
    return groups


def cues_from_words(word_events: list, text: str, duration: float) -> list:
    words = text.split()
    if len(word_events) < max(2, int(len(words) * 0.5)):
        groups = _split_chunks(words, max_words=5, max_chars=44)
        total_chars = sum(max(1, sum(len(w) for w in g)) for g in groups)
        t = 0.05
        cues = []
        usable = max(0.5, duration - 0.12)
        for g in groups:
            span = max(0.45, usable * (max(1, sum(len(w) for w in g)) / total_chars))
            start = t
            end = min(duration - 0.03, start + span)
            cues.append((round(start, 2), round(max(start + 0.2, end), 2), " ".join(g)))
            t = end + 0.02
        return cues

    groups = _split_chunks(words, max_words=5, max_chars=44)
    # Map grouped text onto edge word events sequentially by matching count ratio
    mapped = []
    pos = 0
    for g in groups:
        n = len(g)
        seg = word_events[pos:pos + n]
        if seg:
            start = seg[0]["start"]
            end = seg[-1]["end"]
            # align label to original words in case punctuation differed
            mapped.append((start, end, " ".join(g)))
        pos += n
    if not mapped:
        return cues_from_words([], text, duration)
    fixed = []
    for i, (s, e, label) in enumerate(mapped):
        next_s = mapped[i + 1][0] if i + 1 < len(mapped) else duration - 0.02
        s = max(0.0, s - 0.03)
        e = min(max(s + 0.25, e + 0.08), next_s + 0.05, duration + 0.05)
        fixed.append((round(s, 2), round(e, 2), label))
    return fixed


def ass_time(sec: float) -> str:
    sec = max(0.0, sec)
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def ass_escape(text: str) -> str:
    t = (text or "").replace("\\", "").replace("{", "(").replace("}", ")")
    t = re.sub(r"\s+", " ", t).strip()
    return t


async def _tts_stream(text: str, voice: str, rate: str, out_mp3: Path) -> list:
    # Import lazily so subtitle-timing helpers and unit tests do not require
    # the network TTS package unless voice synthesis is actually requested.
    import edge_tts

    comm = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")
    events = []
    with open(out_mp3, "wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                start = chunk["offset"] / 10_000_000.0
                dur = chunk["duration"] / 10_000_000.0
                events.append({"text": chunk["text"], "start": start, "end": start + dur})
    return events


def synthesize_scene(text: str, voice: str, rate: str, mp3_path: Path) -> tuple:
    """Returns (duration_seconds, cues[(start,end,label)]) for one narration string."""
    mp3_path = Path(mp3_path)
    mp3_path.parent.mkdir(parents=True, exist_ok=True)
    voices = [voice, "en-IN-NeerjaNeural", "hi-IN-SwaraNeural"]
    tried = []
    last_err = None
    for v in voices:
        if v in tried:
            continue
        tried.append(v)
        for attempt in range(2):
            try:
                events = asyncio.run(_tts_stream(text, v, rate, mp3_path))
                dur = media_duration(mp3_path)
                if dur > 0.25:
                    return dur, cues_from_words(events, text, dur)
            except Exception as e:
                last_err = e
    if os.environ.get("DENZA_ALLOW_SILENT") != "1":
        raise RuntimeError(f"Voice nahi ban payi, silent reel rok di: {last_err}")
    # Silent fallback so video still renders with on-screen captions
    dur = max(2.2, len(text.split()) / 2.4)
    import subprocess
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", f"{dur:.2f}", "-c:a", "libmp3lame", str(mp3_path)],
        check=True,
    )
    return dur, cues_from_words([], text, dur)


def build_ass(all_cues: list, total_duration: float, headline: str, brand_name: str, out_ass: Path, width: int = 720, height: int = 1280, style: dict | None = None) -> None:
    """Build subtitles with optional page-specific typography and placement."""
    style = style or {}
    scale = width / 720.0
    size_scale = {"small": 0.82, "medium": 1.0, "large": 1.22}.get(style.get("caption_size"), 1.0)
    main_fs = max(16, int(44 * scale * size_scale))
    head_fs = int(32 * scale)
    font_name = {"sans": "DejaVu Sans", "serif": "DejaVu Serif", "mono": "DejaVu Sans Mono"}.get(style.get("caption_font"), "DejaVu Sans")
    raw_color = style.get("caption_color", "#FFFFFF")
    if not isinstance(raw_color, str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}", raw_color):
        raw_color = "#FFFFFF"
    rr, gg, bb = raw_color[1:3], raw_color[3:5], raw_color[5:7]
    ass_color = f"&H00{bb}{gg}{rr}".upper()
    position = style.get("caption_position", "lower_third")
    alignment = {"top": 8, "middle": 5, "lower_third": 2}.get(position, 2)
    brand_fs = int(21 * scale)
    outline_w = int(10 * scale)
    head_outline = int(14 * scale)
    head_margin_v = int(150 * scale)
    main_margin_v = int((150 if position == 'top' else 0 if position == 'middle' else 285) * scale)

    lines = [
        "[Script Info]",
        "ScriptType: v4.00+",
        f"PlayResX: {width}",
        f"PlayResY: {height}",
        "WrapStyle: 0",
        "ScaledBorderAndShadow: yes",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Main,{font_name},{main_fs},{ass_color},&H000000FF,&H380A121E,&H00000000,-1,0,0,0,100,100,0,0,3,{outline_w},0,{alignment},56,56,{main_margin_v},1",
        f"Style: Head,DejaVu Sans,{head_fs},&H00FFFFFF,&H000000FF,&H00E66400,&H00000000,-1,0,0,0,100,100,0,0,3,{head_outline},0,8,56,56,{head_margin_v},1",
        f"Style: Brand,DejaVu Sans,{brand_fs},&H00FFFFFF,&H000000FF,&H500B1220,&H00000000,-1,0,0,0,100,100,1,0,3,6,0,7,28,28,34,1",
        f"Style: Footer,{font_name},{max(14, int(20 * scale))},{ass_color},&H000000FF,&H500B1220,&H00000000,-1,0,0,0,100,100,0,0,3,4,0,3,40,40,35,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    end_all = max(0.5, total_duration - 0.1)
    brand_label = ass_escape(brand_name)[:26]
    lines.append(f"Dialogue: 1,0:00:00.00,{ass_time(end_all)},Brand,,0,0,0,,{brand_label}")
    footer = ass_escape(style.get("caption_footer", ""))[:80]
    if footer:
        lines.append(f"Dialogue: 1,0:00:00.00,{ass_time(end_all)},Footer,,0,0,0,,{footer}")
    if headline:
        hl_lines = textwrap.wrap(headline.strip(), width=30)[:2]
        hl_text = "\\N".join(ass_escape(ln) for ln in hl_lines)
        lines.append(f"Dialogue: 1,0:00:00.00,{ass_time(end_all)},Head,,0,0,0,,{hl_text}")
    for s, e, label in all_cues:
        if e <= s:
            continue
        wrapped = "\\N".join(textwrap.wrap(label, width=24)[:2])
        lines.append(f"Dialogue: 2,{ass_time(s)},{ass_time(min(end_all, e))},Main,,0,0,0,,{wrapped}")
    Path(out_ass).write_text("\n".join(lines) + "\n", encoding="utf-8")
