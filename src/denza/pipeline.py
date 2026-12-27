import shutil
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import publish, telegram
from .approval import approval_is_valid
from .autopilot import instagram_autopilot_eligible
from .scheduled_queue import due_scheduled_jobs
from .media_store import job_media_path, media_vault_root, store_job_media
from .agent import choose_topic, produce_script
from .team import produce_team_script
from .team_runtime import run_team_for_script
from .qc import evaluate_script, sanitize_script
from .render import render_reel
from .sources import evergreen_candidate, fetch_candidates
from .util import load_json, root_dir, save_json, slugify

BRAIN_DEFAULTS = {
    "brand_name": "Denza",
    "page_handle": "@yourpage",
    "niche": "AI tools and practical tech news for Indian creators",
    "search_query": "AI tools India technology",
    "language": "hinglish",
    "voice": "en-IN-NeerjaNeural",
    "voice_rate": "+8%",
    "target_duration_sec": 38,
    "resolution": "720x1280",
    "mode": "approve",
    "autopilot_enabled": False,
    "team_mode_enabled": False,
    "paused": False,
    "qc_min_score": 72,
    "daily_post_limit": 4,
    "banned_words": ["guaranteed profit", "100% guarantee", "sure shot"],
    "custom_instructions": "",
    "rss_feeds": [],
    "auto_post_youtube": False,
    "youtube_privacy": "private",
    "auto_post_instagram": False,
    "team_mode_enabled": False,
}


def load_brain() -> dict:
    b = dict(BRAIN_DEFAULTS)
    b.update(load_json(root_dir() / "brain.json", {}))
    return b


def save_brain(brain: dict) -> None:
    save_json(root_dir() / "brain.json", brain)


def load_queue() -> list:
    return load_json(root_dir() / "data" / "queue.json", [])


def save_queue(q: list) -> None:
    save_json(root_dir() / "data" / "queue.json", q[:80])


def load_state() -> dict:
    return load_json(root_dir() / "data" / "state.json", {})


def save_state(s: dict) -> None:
    save_json(root_dir() / "data" / "state.json", s)


def load_history() -> list:
    return load_json(root_dir() / "data" / "history.json", [])


def save_history(h: list) -> None:
    save_json(root_dir() / "data" / "history.json", h[-120:])


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _ist_date(iso: str) -> str:
    return datetime.fromisoformat(iso).astimezone(timezone(timedelta(hours=5, minutes=30))).date().isoformat()


def daily_limit_reached(queue: list, brain: dict) -> bool:
    today = _ist_date(now_iso())
    posted = sum(1 for j in queue if j.get("posted_at") and _ist_date(j["posted_at"]) == today)
    return posted >= int(brain.get("daily_post_limit", 4))


def process_due_scheduled_jobs(limit: int = 10) -> list:
    """Process due scheduled jobs when invoked by a trusted persistent worker.

    This is a worker entry point, not a cron service. Hosting must invoke it
    periodically and provide persistent private media storage.
    """
    brain = load_brain()
    if brain.get("paused") is True:
        return []
    queue = load_queue()
    due = due_scheduled_jobs(queue, limit=limit)
    processed = []
    for candidate in due:
        job = next((item for item in queue if item.get("id") == candidate.get("id")), None)
        if job is None or job.get("publish_attempted_at") or job.get("posted_at"):
            continue
        media_file = job_media_path(root_dir() / "private_media", job["id"])
        if not media_file.is_file():
            job["publish_error"] = "Private media unavailable; persistent storage mount is required."
            save_queue(queue)
            try:
                telegram.send_message(
                    f"DENZA scheduled job {job.get('id')} blocked: private media missing. "
                    "Worker storage must be persistent; no upload was attempted."
                )
            except Exception:
                pass
            processed.append(job)
            continue
        # Persist an attempt marker before external side effects to avoid
        # duplicate publishing if the worker is restarted mid-request.
        job["publish_attempted_at"] = now_iso()
        save_queue(queue)
        results, status, message = publish_job_now(job, brain)
        job["publish_results"] = results
        job["status"] = "posted" if any(r.get("ok") for r in results) else (
            "publish_failed" if results else "approved"
        )
        if job["status"] == "posted":
            job["posted_at"] = now_iso()
        else:
            job["publish_error"] = message[:500]
        save_queue(queue)
        try:
            telegram.send_message(
                f"DENZA scheduled job {job.get('id')}: {job['status']}\\n{message[:700]}"
            )
        except Exception:
            pass
        processed.append(job)
    if processed:
        sync_dashboard()
    return processed


def sync_dashboard() -> None:
    root = root_dir()
    q = load_queue()
    brain = load_brain()
    state = load_state()
    covers_dir = root / "docs" / "assets" / "covers"
    covers_dir.mkdir(parents=True, exist_ok=True)
    for job in q:
        cp = job.get("local_cover_path")
        dest_rel = f"assets/covers/{job['id']}.jpg"
        dest = root / "docs" / dest_rel
        if cp and Path(cp).exists():
            shutil.copyfile(cp, dest)
            job["thumbnail"] = dest_rel
        elif not job.get("thumbnail"):
            job["thumbnail"] = ""

    stats = {
        "total": len(q),
        "awaiting_approval": sum(1 for j in q if j.get("status") == "awaiting_approval"),
        "approved": sum(1 for j in q if j.get("status") == "approved"),
        "posted": sum(1 for j in q if j.get("status") == "posted"),
        "rejected": sum(1 for j in q if j.get("status") == "rejected"),
        "avg_qc": round(sum(j.get("qc", {}).get("score", 0) for j in q) / len(q)) if q else 0,
    }
    save_queue(q)
    save_json(root / "docs" / "data" / "status.json", {
        "updated_at": now_iso(),
        "stats": stats,
        "paused": bool(brain.get("paused")),
        "queue": q[:60],
        "recent_runs": (state.get("last_runs") or [])[:8],
    })
    save_json(root / "docs" / "data" / "brain.json", brain)


def _pick_topic(brain: dict, state: dict, topic_override: str = ""):
    if topic_override and topic_override.strip():
        t = topic_override.strip()
        return {
            "title": t,
            "summary": f"User-requested topic in niche: {brain.get('niche')}. Provide accurate practical explanation, avoid unverified numbers.",
            "url": "",
            "source_name": "User Brief",
            "image": "",
            "kind": "brief",
        }
    cands = fetch_candidates(brain, state, limit=20)
    if cands:
        return choose_topic(cands, brain, load_history())
    return evergreen_candidate(brain, state)


def run_pipeline(count: int = 1, topic_override: str = "", mode_override: str = "", force: bool = False) -> list:
    root = root_dir()
    brain = load_brain()
    state = load_state()
    queue = load_queue()
    history = load_history()
    if brain.get("paused") and not force and not topic_override:
        telegram.send_message("Denza paused hai. Resume karne ke liye /resume bhejo ya Dashboard se Start Run dabao.")
        return []

    mode = mode_override or brain.get("mode", "approve")
    count = max(1, min(int(count or 1), int(brain.get("max_videos_per_run", 2))))
    created_jobs = []

    for i in range(count):
        job_id = f"{datetime.now(timezone.utc).strftime('%m%d%H%M')}-{uuid.uuid4().hex[:6]}"
        topic_info = _pick_topic(brain, state, topic_override=topic_override if i == 0 else "")

        team_meta = None
        if brain.get("team_mode_enabled") is True:
            try:
                script, team_meta = run_team_for_script(topic_info, brain, history)
                script = sanitize_script(script, brain)
                qc = evaluate_script(script, brain, history, use_llm=False)
                provider = "five-agents-two-judges"
                attempts = int(team_meta.get("revision_rounds", 0)) + 1
            except Exception as team_error:
                script = {"topic": topic_info.get("title", ""), "hook": "", "scenes": [], "caption": "", "hashtags": []}
                provider = "five-agents-two-judges-blocked"
                qc = {"passed": False, "score": 0, "critical": True, "checks": [
                    {"name": "5+2 team", "passed": False, "detail": str(team_error)[:300]}
                ]}
                attempts = 0
        else:
            team_review = None
        if brain.get("team_mode_enabled") is True:
            script, provider, qc, attempts, team_review = produce_team_script(topic_info, brain, history)
        else:
            script, provider, qc, attempts = produce_script(topic_info, brain, history)

        job = {
            "id": job_id,
            "created_at": now_iso(),
            "status": "rendering",
            "mode": mode,
            "llm_provider": provider,
            "attempts": attempts,
            "source_title": topic_info.get("title", ""),
            "topic_kind": topic_info.get("kind", ""),
            "video_url": "",
            "thumbnail": "",
            "publish_results": [],
            "team_review": team_review,
        }

        if not qc["passed"]:
            job["status"] = "rejected"
            job["script"] = script
            job["qc"] = qc
            job["error"] = "QC Controller ne script reject kar di (auto-rewrite ke baad bhi score low)."
            queue.insert(0, job)
            save_queue(queue)
            sync_dashboard()
            telegram.send_message(
                f"DENZA QC REJECT\nTopic: {script.get('topic')[:90]}\nQC Score: {qc['score']}/100\nKoi video upload nahi kiya — page safe raha."
            )
            created_jobs.append(job)
            continue

        try:
            out_dir = root / "output" / job_id
            render_info = render_reel(script, topic_info, brain, out_dir)
            video_path = Path(render_info["video_path"])
            # Store an opaque media key in the private worker vault. Hosted
            # Actions storage is ephemeral; production needs a persistent volume.
            media_info = store_job_media(video_path, media_vault_root(root / "private_media"), job_id)
            # Never expose videos as public GitHub Release or Pages assets.
            video_url = ""

            job.update({
                "status": "awaiting_approval" if mode == "approve" else "approved",
                "script": script,
                "qc": qc,
                "duration_sec": render_info["duration_sec"],
                "resolution": render_info["resolution"],
                "size_mb": render_info["size_mb"],
                "video_url": video_url,
                "media_key": media_info["media_key"],
                "media_size_bytes": media_info["size_bytes"],
                "storage_status": "private_configured_path" if media_vault_root(root / "private_media") != (root / "private_media").resolve() else "private_local_ephemeral",
                "local_cover_path": render_info["cover_path"],
            })
            state.setdefault("seen_urls", []).append(topic_info.get("url", ""))
            state["seen_urls"] = list(dict.fromkeys([u for u in state["seen_urls"] if u]))[-400:]
            state.setdefault("seen_titles", []).append(topic_info.get("title", ""))
            state["seen_titles"] = state["seen_titles"][-400:]
            history.append({"hook": script.get("hook", ""), "topic": script.get("topic", ""), "date": job["created_at"]})

            queue.insert(0, job)
            save_queue(queue)
            save_state(state)
            save_history(history)

            if mode == "auto":
                results, status_after, summary_msg = publish_job_now(job, brain)
                job["publish_results"] = results
                job["status"] = status_after
                save_queue(queue)

            sync_dashboard()
            tags = " ".join(f"#{t}" for t in script.get("hashtags", [])[:5])
            tg_caption = f"{script.get('caption', '')}\n\n{tags}"
            telegram.send_reel(video_path, tg_caption, job_id, qc["score"], script.get("headline", script.get("topic", "")))
            created_jobs.append(job)
        except Exception as e:
            job["status"] = "failed"
            job["error"] = str(e)[:400]
            queue.insert(0, job)
            save_queue(queue)
            sync_dashboard()
            telegram.send_message(f"Denza render error: {str(e)[:300]}")
            created_jobs.append(job)

    state.setdefault("last_runs", []).insert(0, {
        "time": now_iso(),
        "count": len(created_jobs),
        "result": "ok" if any(j["status"] != "failed" for j in created_jobs) else "error",
    })
    state["last_runs"] = state["last_runs"][:10]
    save_state(state)
    sync_dashboard()
    return created_jobs


def publish_job_now(job: dict, brain: dict) -> tuple:
    manual_approved = approval_is_valid(job)
    instagram_auto_ok, instagram_auto_reason = instagram_autopilot_eligible(
        job, brain, load_queue()
    )
    if not manual_approved and not instagram_auto_ok:
        return [], "awaiting_approval", (
            "Publishing blocked: explicit approval required or Instagram autopilot gate not met. "
            + instagram_auto_reason
        )
    results = []
    attempted = False
    root = root_dir()
    private_video_path = job_media_path(root / "private_media", job["id"])
    legacy_video_path = root / "output" / job["id"] / "reel.mp4"
    video_path = private_video_path if private_video_path.is_file() else legacy_video_path
    script = job.get("script", {})
    tags = script.get("hashtags", [])
    caption = f"{script.get('caption', '')}\n\n" + " ".join(f"#{t}" for t in tags)

    # Require the private media file before attempting either platform.
    wants_youtube = bool(brain.get("auto_post_youtube")) and manual_approved
    wants_instagram = bool(brain.get("auto_post_instagram")) and (manual_approved or instagram_auto_ok)
    if (wants_youtube or wants_instagram) and not video_path.is_file():
        return [], "approved", "Publishing blocked: private video file is unavailable on this worker."
    # Cross-run access requires a persistent private_media volume.

    if daily_limit_reached(load_queue(), brain):
        return results, "approved", "Aaj ki daily post limit poori ho gayi. Kal dobara Approve karo."

    # YouTube always requires an explicit per-post human approval.
    want_yt = wants_youtube
    # Instagram may use the opt-in 10-approval learning gate.
    want_ig = wants_instagram

    if want_yt:
        if publish.has_youtube_creds():
            attempted = True
            try:
                results.append(publish.publish_youtube(
                    video_path,
                    script.get("headline") or script.get("topic", "Shorts"),
                    caption,
                    tags,
                    brain.get("youtube_privacy", "private"),
                ))
            except Exception as e:
                results.append({"ok": False, "platform": "youtube", "error": str(e)[:300]})
        else:
            results.append({"ok": False, "platform": "youtube", "error": "YouTube API secrets GitHub mein set nahi hain."})

    if want_ig:
        if publish.has_instagram_creds():
            vurl = job.get("video_url", "")
            if str(vurl).startswith("https://"):
                attempted = True
                try:
                    results.append(publish.publish_instagram(vurl, caption))
                except Exception as e:
                    results.append({"ok": False, "platform": "instagram", "error": str(e)[:300]})
            else:
                results.append({"ok": False, "platform": "instagram", "error": "Public MP4 URL available nahi hai."})
        else:
            results.append({"ok": False, "platform": "instagram", "error": "Instagram secrets GitHub mein set nahi hain."})

    successes = [r for r in results if r.get("ok")]
    if successes and attempted:
        status = "posted"
        job["posted_at"] = now_iso()
    else:
        status = "approved"

    lines = [f"DENZA {('POSTED' if status == 'posted' else 'APPROVED')} — QC {job.get('qc', {}).get('score', 0)}/100"]
    for r in results:
        if r.get("ok"):
            lines.append(f"• {r['platform'].upper()} uploaded: {r.get('url') or r.get('id')}")
        else:
            lines.append(f"• {r.get('platform', 'note').upper()}: {r.get('error', '')}")
    if not results:
        lines.append("Auto-post toggles OFF hain. MP4 download karke manually post kar sakte ho:")
        if str(job.get("video_url", "")).startswith("http"):
            lines.append(job["video_url"])
    return results, status, "\n".join(lines)


def handle_control(action: str, job_id: str) -> str:
    brain = load_brain()
    queue = load_queue()
    job = next((j for j in queue if j.get("id") == job_id), None)
    if not job:
        msg = f"Job {job_id} queue mein nahi mila."
        telegram.send_message(msg)
        return msg

    if action == "reject":
        job["status"] = "rejected"
        save_queue(queue)
        sync_dashboard()
        msg = f"Rejected: {job.get('script', {}).get('headline', job_id)[:80]} — kahi post nahi hoga."
        telegram.send_message(msg)
        return msg

    if action in ("regen", "regenerate"):
        job["status"] = "rejected"
        save_queue(queue)
        topic_title = job.get("script", {}).get("topic") or job.get("source_title", "")
        run_pipeline(count=1, topic_override=f"{topic_title} (fresh angle, completely new hook)", force=True)
        msg = "Purani reel reject ki, naya angle generate ho raha hai."
        telegram.send_message(msg)
        return msg

    if action == "approve":
        if job.get("status") == "posted":
            return "Yeh reel pehle se posted hai."
        job["status"] = "approved"
        job["approved_at"] = now_iso()
        job["approved_by"] = "explicit_user_action"
        video_path = root_dir() / "output" / job_id / "reel.mp4"
        # Use only the private backend-local file; never fetch a public video asset.
        if not video_path.exists() and job.get("local_video_path"):
            candidate = Path(job["local_video_path"]).resolve()
            if candidate.is_file():
                video_path = candidate
        results, status, summary_msg = publish_job_now(job, brain)
        job["publish_results"] = results
        job["status"] = status
        save_queue(queue)
        sync_dashboard()
        telegram.send_message(summary_msg)
        return summary_msg

    return f"Unknown action: {action}"


def listen_telegram() -> None:
    brain = load_brain()
    state = load_state()
    offset = int(state.get("telegram_offset", 0))
    updates = telegram.get_updates(offset)
    allowed_chat = __import__("os").environ.get("TELEGRAM_CHAT_ID", "").strip()
    max_update = offset

    for u in updates:
        uid = u.get("update_id", 0)
        max_update = max(max_update, uid + 1)

        cb = u.get("callback_query")
        if cb:
            data = cb.get("data", "")
            msg_chat = str(cb.get("message", {}).get("chat", {}).get("id", ""))
            if allowed_chat and msg_chat != allowed_chat:
                continue
            if ":" in data:
                action, job_id = data.split(":", 1)
                telegram.answer_callback(cb.get("id", ""), f"{action} processing...")
                handle_control(action, job_id)
            continue

        msg = u.get("message") or {}
        chat_id = str(msg.get("chat", {}).get("id", ""))
        text = (msg.get("text") or "").strip()
        if not text or (allowed_chat and chat_id != allowed_chat):
            continue

        if text.startswith(("/start", "/help")):
            telegram.send_message(
                "DENZA REMOTE CONTROL\n"
                "/status — queue aur QC summary\n"
                "/generate — abhi 1 reel banao\n"
                "/generate <topic> — specific topic par reel\n"
                "/niche <naam> — niche badlo\n"
                "/lang <hinglish|hindi|english> — bhasha\n"
                "/mode <approve|auto> — approval mode\n"
                "/pause aur /resume — autopilot pause/resume"
            )
        elif text.startswith("/status"):
            q = load_queue()
            counts = {s: sum(1 for j in q if j.get("status") == s) for s in ("awaiting_approval", "posted", "approved", "rejected")}
            recent = "\n".join(f"- [{j.get('status')}] QC {j.get('qc', {}).get('score', 0)}: {j.get('script', {}).get('headline', '')[:45]}" for j in q[:3]) or "Abhi queue khaali hai."
            telegram.send_message(
                f"Denza {'PAUSED' if brain.get('paused') else 'ACTIVE'} | Mode: {brain.get('mode')}\n"
                f"Niche: {brain.get('niche')}\n"
                f"Review: {counts['awaiting_approval']} | Posted: {counts['posted']} | Approved: {counts['approved']} | Rejected: {counts['rejected']}\n\n{recent}"
            )
        elif text.startswith("/generate"):
            arg = text[len("/generate"):].strip()
            telegram.send_message("Theek hai, Denza reel bana raha hai — kuch minute mein video aayegi.")
            run_pipeline(count=1, topic_override=arg, force=True)
        elif text.startswith("/niche "):
            niche = text[7:].strip()[:160]
            if len(niche) >= 3:
                brain["niche"] = niche
                brain["search_query"] = niche
                save_brain(brain)
                sync_dashboard()
                telegram.send_message(f"Brain update ho gaya. Naya niche: {niche}")
        elif text.startswith("/lang "):
            lang = text[6:].strip().lower()
            if lang in ("hinglish", "hindi", "english"):
                brain["language"] = lang
                brain["voice"] = "hi-IN-SwaraNeural" if lang == "hindi" else ("en-IN-NeerjaNeural" if lang == "hinglish" else "en-US-AriaNeural")
                save_brain(brain)
                sync_dashboard()
                telegram.send_message(f"Language set: {lang}, Voice: {brain['voice']}")
        elif text.startswith("/mode "):
            m = text[6:].strip().lower()
            if m in ("approve", "auto"):
                brain["mode"] = m
                save_brain(brain)
                sync_dashboard()
                telegram.send_message(f"Autopilot mode set: {m}")
        elif text == "/pause":
            brain["paused"] = True
            save_brain(brain)
            sync_dashboard()
            telegram.send_message("Denza autopilot pause kar diya.")
        elif text == "/resume":
            brain["paused"] = False
            save_brain(brain)
            sync_dashboard()
            telegram.send_message("Denza autopilot resume ho gaya.")

    state = load_state()  # commands ke dauraan pipeline ne state badli ho sakti hai
    state["telegram_offset"] = max_update
    save_state(state)
