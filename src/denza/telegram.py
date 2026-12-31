import os
from pathlib import Path

from .util import default_dashboard_url, http_session


def enabled() -> bool:
    return bool(os.environ.get("TELEGRAM_BOT_TOKEN", "").strip() and os.environ.get("TELEGRAM_CHAT_ID", "").strip())


def _base() -> str:
    return f"https://api.telegram.org/bot{os.environ['TELEGRAM_BOT_TOKEN'].strip()}"


def send_message(text: str, reply_markup=None) -> dict:
    if not enabled():
        return {}
    payload = {
        "chat_id": os.environ["TELEGRAM_CHAT_ID"].strip(),
        "text": text[:3900],
        "disable_web_page_preview": True,
    }
    if reply_markup:
        payload["reply_markup"] = reply_markup
    try:
        r = http_session().post(f"{_base()}/sendMessage", json=payload, timeout=25)
        return r.json()
    except Exception:
        return {}


def send_approval_request(job_id: str, topic: str, hook: str, caption: str, qc_score: int) -> dict:
    """Send script-only approval; video rendering starts after a human approves."""
    keyboard = {"inline_keyboard": [[
        {"text": "Approve & Render", "callback_data": f"approve:{job_id}"},
        {"text": "Reject", "callback_data": f"reject:{job_id}"},
    ]]}
    text = (
        f"DENZA SCRIPT REVIEW\\nQC Score: {qc_score}/100\\nTopic: {topic[:180]}\\n"
        f"Hook: {hook[:500]}\\nCaption: {caption[:700]}\\n"
        "No video has been rendered or published yet. Approve to render."
    )
    return send_message(text, reply_markup=keyboard)


def send_reel(video_path: Path, caption: str, job_id: str, qc_score: int, headline: str) -> dict:
    if not enabled():
        return {}
    kb = {"inline_keyboard": []}
    dash = default_dashboard_url()
    if dash:
        kb["inline_keyboard"].append([{"text": "Instant Approve / Reject Panel", "url": f"{dash}?job={job_id}"}])
    kb["inline_keyboard"].append([
        {"text": "Approve", "callback_data": f"approve:{job_id}"},
        {"text": "Reject", "callback_data": f"reject:{job_id}"},
        {"text": "New Angle", "callback_data": f"regen:{job_id}"},
    ])
    text = f"DENZA REEL READY\nQC Score: {qc_score}/100\n\n{headline}\n\n{caption}"[:980]
    try:
        with open(video_path, "rb") as f:
            r = http_session().post(
                f"{_base()}/sendVideo",
                data={
                    "chat_id": os.environ["TELEGRAM_CHAT_ID"].strip(),
                    "caption": text,
                    "supports_streaming": "true",
                    "reply_markup": __import__("json").dumps(kb),
                },
                files={"video": (f"{job_id}.mp4", f, "video/mp4")},
                timeout=120,
            )
        return r.json()
    except Exception as e:
        send_message(f"Video Telegram par send nahi hui ({e}). Dashboard dekho: {dash}")
        return {}


def answer_callback(callback_query_id: str, text: str = "") -> None:
    if not enabled() or not callback_query_id:
        return
    try:
        http_session().post(f"{_base()}/answerCallbackQuery", json={
            "callback_query_id": callback_query_id,
            "text": text[:190],
        }, timeout=15)
    except Exception:
        pass


def get_updates(offset: int) -> list:
    if not enabled():
        return []
    try:
        r = http_session().get(f"{_base()}/getUpdates", params={"offset": offset, "timeout": 0}, timeout=20)
        data = r.json()
        if data.get("ok"):
            return data.get("result", [])
    except Exception:
        pass
    return []
