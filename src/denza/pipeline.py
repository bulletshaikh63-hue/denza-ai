import shutil
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import publish, telegram
from .agent import choose_topic, produce_script
from .team_runtime import run_team_for_script
from .qc import evaluate_script, sanitize_script
from .render import render_reel
from .sources import evergreen_candidate, fetch_candidates
from .util import load_json, root_dir, save_json, slugify
from .page_profiles import apply_page_profile, load_page_profile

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


def autopilot_is_ready(brain: dict, state: dict) -> bool:
    """Only Instagram can autopublish after ten consecutive human approvals."""
    try:
        streak = int(state.get("approval_streak", 0) or 0)
    except (TypeError, ValueError):
        streak = 0
    return (
        brain.get("autopilot_enabled") is True
        and streak >= 10
        and brain.get("auto_post_instagram") is True
        and publish.has_instagram_creds()
    )


def run_pipeline(count: int = 1, topic_override: str = "", mode_override: str = "", force: bool = False, page_id: str = "") -> list:
    root = root_dir()
    brain = load_brain()
    if page_id:
        brain = apply_page_profile(brain, load_page_profile(root, page_id))
    state = load_state()
    queue = load_queue()
    history = load_history()
    if brain.get("paused") and not force and not topic_override:
        telegram.send_message("Denza paused hai. Resume karne ke liye /resume bhejo ya Dashboard se Start Run dabao.")
        return []

    team_mode = brain.get("team_mode_enabled") is True
    # Autopilot is fail-closed: ten consecutive human approvals, explicit enablement,
    # Instagram toggle and configured credentials are all required. YouTube stays manual.
    requested_mode = mode_override or brain.get("mode", "approve")
    autopilot_ready = requested_mode == "auto" and autopilot_is_ready(brain, state)
    mode = "approve" if team_mode or requested_mode != "auto" or not autopilot_ready else "autopilot_instagram"
    count = max(1, min(int(count or 1), int(brain.get("max_videos_per_run", 2))))
    created_jobs = []

    for i in range(count):
        job_id = f"{datetime.now(timezone.utc).strftime('%m%d%H%M')}-{uuid.uuid4().hex[:6]}"
        topic_info = _pick_topic(brain, state, topic_override=topic_override if i == 0 else "")

        team_meta = None
        if team_mode:
            try:
                script, team_meta = run_team_for_script(topic_info, brain, history)
                script = sanitize_script(script, brain)
                qc = evaluate_script(script, brain, history, use_llm=False)
                provider = "five-agents-two-judges"
                attempts = int(team_meta.get("revision_rounds", 0)) + 1
            except Exception as team_error:
                team_meta = getattr(team_error, "review", None) or {
                    "team_status": "blocked",
                    "agents": ["scout", "strategist", "creator", "editor", "publisher"],
                    "judges": ["sentinel", "oracle"],
                    "agent_results": {},
                    "judge_results": {},
                    "error": str(team_error)[:500],
                    "human_approval_required": True,
                    "published": False,
                }
                team_meta.setdefault("error", str(team_error)[:500])
                team_meta["human_approval_required"] = True
                team_meta["published"] = False
                script = {"topic": topic_info.get("title", ""), "hook": "", "scenes": [], "caption": "", "hashtags": []}
                provider = "five-agents-two-judges-blocked"
                qc = {"passed": False, "score": 0, "critical": True, "checks": [
                    {"name": "5+2 team", "passed": False, "detail": str(team_error)[:300]}
                ]}
                attempts = 0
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
            "page_id": page_id or "default",
            "video_url": "",
            "thumbnail": "",
            "publish_results": [],
            "team_review": team_meta,
        }

        if not qc["passed"]:
            job["status"] = "rejected"
            job["script"] = script
            job["qc"] = qc
            job["error"] = (
                str(team_meta.get("error") or "Five-agent review did not pass; render and publish blocked.")
                if team_mode and team_meta and team_meta.get("team_status") != "ready_for_human_approval"
                else "QC Controller ne script reject kar di (auto-rewrite ke baad bhi score low)."
            )
            queue.insert(0, job)
            save_queue(queue)
            sync_dashboard()
            telegram.send_message(
                f"DENZA QC REJECT\nTopic: {script.get('topic')[:90]}\nQC Score: {qc['score']}/100\nKoi video upload nahi kiya — page safe raha."
            )
            created_jobs.append(job)
            continue

        if team_mode:
            # Approval-first: persist the reviewed script and evidence before rendering.
            job.update({
                "status": "awaiting_approval",
                "script": script,
                "qc": qc,
                "topic_info": topic_info,
                "rendered": False,
            })
            queue.insert(0, job)
            save_queue(queue)
            sync_dashboard()
            telegram.send_approval_request(
                job_id, topic_info.get("title", ""), script.get("hook", ""),
                script.get("caption", ""), int(qc.get("score", 0))
            )
            created_jobs.append(job)
            continue

        try:
            out_dir = root / "output" / job_id
            render_info = render_reel(script, topic_info, brain, out_dir)
            video_path = Path(render_info["video_path"])
            release_url = publish.upload_release_asset(video_path, job_id)
            if release_url:
                video_url = release_url
            else:
                local_dir = root / "docs" / "assets" / "videos"
                local_dir.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(video_path, local_dir / f"{job_id}.mp4")
                video_url = f"assets/videos/{job_id}.mp4"

            job.update({
                "status": "awaiting_approval" if mode == "approve" else "approved",
                "script": script,
                "qc": qc,
                "duration_sec": render_info["duration_sec"],
                "resolution": render_info["resolution"],
                "size_mb": render_info["size_mb"],
                "video_url": video_url,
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

            if mode == "autopilot_instagram":
                results, status_after, summary_msg = publish_job_now(job, brain, autopilot=True)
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


def publish_job_now(job: dict, brain: dict, autopilot: bool = False) -> tuple:
    results = []
    attempted = False
    out_dir = root_dir() / "output" / job["id"]
    video_path = out_dir / "reel.mp4"
    script = job.get("script", {})
    tags = script.get("hashtags", [])
    caption = f"{script.get('caption', '')}\n\n" + " ".join(f"#{t}" for t in tags)

    saved = root_dir() / "docs" / "assets" / "videos" / f"{job['id']}.mp4"
    if not video_path.exists() and saved.exists():
        video_path = saved

    if daily_limit_reached(load_queue(), brain):
        return results, "approved", "Aaj ki daily post limit poori ho gayi. Kal dobara Approve karo."

    want_yt = bool(brain.get("auto_post_youtube")) and not autopilot
    want_ig = bool(brain.get("auto_post_instagram"))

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

    page_id = job.get("page_id", "")
    if page_id and page_id != "default":
        brain = apply_page_profile(brain, load_page_profile(root_dir(), page_id))

    if action == "reject":
        state = load_state()
        state["approval_streak"] = 0
        save_state(state)
        job["status"] = "rejected"
        save_queue(queue)
        sync_dashboard()
        msg = f"Rejected: {job.get('script', {}).get('headline', job_id)[:80]} — kahi post nahi hoga."
        telegram.send_message(msg)
        return msg

    if action in ("regen", "regenerate"):
        state = load_state()
        state["approval_streak"] = 0
        save_state(state)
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
        if job.get("team_review") and job.get("team_review", {}).get("team_status") != "ready_for_human_approval":
            return "Team review pass nahi hua; render/publish blocked hai."
        if job.get("team_review") and not job.get("rendered"):
            if job.get("status") != "awaiting_approval":
                return "Team job human approval ke liye ready nahi hai."
            try:
                render_info = render_reel(
                    job.get("script", {}),
                    job.get("topic_info", {}),
                    brain,
                    root_dir() / "output" / job_id,
                )
                job["rendered"] = True
                job["duration_sec"] = render_info.get("duration_sec", 0)
                job["resolution"] = render_info.get("resolution", "")
                job["size_mb"] = render_info.get("size_mb", 0)
                job["local_cover_path"] = render_info.get("cover_path", "")
                # Keep the rendered file in the private job workspace. Do not upload
                # it to a public GitHub Release or copy it into the public dashboard.
                job["video_url"] = ""
                save_queue(queue)
                sync_dashboard()
            except Exception as exc:
                job["status"] = "failed"
                job["error"] = f"Approved job render failed: {str(exc)[:300]}"
                save_queue(queue)
                sync_dashboard()
                return job["error"]
        video_path = root_dir() / "output" / job_id / "reel.mp4"
        # If running in a fresh runner for a previously committed job, MP4 is hosted on Release;
        # YouTube upload needs local file — download it from release URL if missing.
        if not video_path.exists() and str(job.get("video_url", "")).startswith("https://"):
            video_path.parent.mkdir(parents=True, exist_ok=True)
            try:
                from .util import http_session
                r = http_session().get(job["video_url"], timeout=120)
                r.raise_for_status()
                video_path.write_bytes(r.content)
            except Exception as e:
                job["status"] = "approved"
                job["error"] = f"Local MP4 fetch failed for YouTube: {e}"
                save_queue(queue)
                sync_dashboard()
                return "MP4 download error: " + str(e)[:200]
        results, status, summary_msg = publish_job_now(job, brain)
        if not job.get("approval_recorded"):
            state = load_state()
            state["approval_streak"] = min(1000, int(state.get("approval_streak", 0) or 0) + 1)
            save_state(state)
            job["approval_recorded"] = True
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
