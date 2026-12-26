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


def send_reel(video_path: Path, caption: str, job_id: str, qc_score: int, headline: str) -> dict:
    """Send a text-only notification; video previews stay inside the DENZA dashboard."""
    if not enabled():
        return {}
    dash = default_dashboard_url()
    link = f"{dash}?job={job_id}" if dash else dash
    text = (
        f"DENZA REEL READY\\nQC Score: {qc_score}/100\\n\\n"
        f"{headline}\\n\\n{caption[:650]}\\n\\n"
        f"Open DENZA dashboard to preview and approve: {link or 'Dashboard URL not configured'}"
    )
    return send_message(text)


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
