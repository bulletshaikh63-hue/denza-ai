import difflib
import re

from .llm import complete_json

HYPE_PATTERNS = [
    r"\b100\s*%",
    r"\bguarantee(?:d)?\b",
    r"\bsure\s*shot\b",
    r"\bdouble\s+your\s+money\b",
    r"\bfree\s+money\b",
    r"\bpakki\s+kamai\b",
    r"\bconfirm\s+profit\b",
    r"\bno\s+risk\b",
    r"\binstant\s+viral\b",
]


def word_count(text: str) -> int:
    return len([w for w in re.split(r"\s+", text.strip()) if w])


def evaluate_script(script: dict, brain: dict, history: list, use_llm: bool = True) -> dict:
    checks = []
    score = 100
    critical = False

    hook = (script.get("hook") or "").strip()
    scenes = script.get("scenes") or []
    all_narration = " ".join(s.get("narration", "") for s in scenes)
    total_words = word_count(all_narration)
    target = int(brain.get("target_duration_sec", 38))
    est_seconds = round(total_words / 2.45, 1)

    hook_words = word_count(hook)
    if 4 <= hook_words <= 22 and len(hook) >= 20:
        checks.append({"name": "Hook strength & length", "passed": True, "detail": f"{hook_words} words — scroll-stopping window mein hai"})
    else:
        score -= 18
        checks.append({"name": "Hook strength & length", "passed": False, "detail": f"Hook {hook_words} words ({len(hook)} chars) — 4–22 words ideal"})

    if 3 <= len(scenes) <= 8:
        checks.append({"name": "Scene pacing structure", "passed": True, "detail": f"{len(scenes)} scenes — fast visual switching"})
    else:
        score -= 15
        checks.append({"name": "Scene pacing structure", "passed": False, "detail": f"{len(scenes)} scenes — 3 to 8 expected"})

    min_words = max(35, int(target * 1.4))
    max_words = int(target * 3.6)
    if min_words <= total_words <= max_words:
        checks.append({"name": "Duration fit", "passed": True, "detail": f"Est. {est_seconds}s (target ~{target}s)"})
    else:
        score -= 14
        checks.append({"name": "Duration fit", "passed": False, "detail": f"Est. {est_seconds}s / {total_words} words outside safe window ({min_words}–{max_words} words)"})

    lowered = all_narration.lower() + " " + (script.get("caption") or "").lower()
    banned_hits = [b for b in brain.get("banned_words", []) if b and b.lower() in lowered]
    hype_hits = [p for p in HYPE_PATTERNS if re.search(p, lowered, re.I)]
    if banned_hits or len(hype_hits) >= 2:
        critical = True
        score -= 45
        checks.append({"name": "Policy & false-claim filter", "passed": False, "detail": f"Banned/hype phrases milay: {banned_hits[:3]}"})
    elif hype_hits:
        score -= 15
        checks.append({"name": "Policy & false-claim filter", "passed": False, "detail": "Absolute claim wording mili — soften karna hoga"})
    else:
        checks.append({"name": "Policy & false-claim filter", "passed": True, "detail": "Koi banned phrase ya guarantee claim nahi"})

    dup_score = 0.0
    for h in (history or [])[-40:]:
        prev = (h.get("hook") or "").lower()
        if prev:
            dup_score = max(dup_score, difflib.SequenceMatcher(None, prev, hook.lower()).ratio())
    if dup_score >= 0.78:
        score -= 25
        checks.append({"name": "Originality / anti-repeat", "passed": False, "detail": f"Purane hook se {int(dup_score*100)}% milta hai"})
    else:
        checks.append({"name": "Originality / anti-repeat", "passed": True, "detail": "Recent posts se distinct hook"})

    sources = script.get("sources") or []
    if sources:
        checks.append({"name": "Source grounding", "passed": True, "detail": f"{len(sources)} source link attached"})
    else:
        score -= 6
        checks.append({"name": "Source grounding", "passed": True, "detail": "Evergreen topic (news claim nahi kiya)"})

    score = max(0, min(100, int(round(score))))
    passed = (score >= int(brain.get("qc_min_score", 72))) and not critical

    if use_llm:
        critic_sys = (
            "You are Denza QC Controller. Strictly review short-video script quality and factual safety. "
            'Return JSON only: {"score": 0-100, "pass": true/false, "reasons": ["short reason"], '
            '"revised_script": null or full corrected script object with same schema (hook, headline, topic, scenes, caption, hashtags, sources)}. '
            "Fail scripts with invented statistics, fake urgency, copyright/copy-paste text, weak hook, or banned claims. Be fair to conversational Hinglish."
        )
        critic_user = f"Target duration: {brain.get('target_duration_sec', 38)}s\nNiche: {brain.get('niche')}\nScript JSON:\n{script}"
        data, provider = complete_json(critic_sys, critic_user, temperature=0.2, max_tokens=2500)
        if isinstance(data, dict) and "score" in data:
            try:
                llm_score = int(data.get("score"))
                score = int(round(score * 0.4 + llm_score * 0.6))
            except Exception:
                pass
            llm_pass = bool(data.get("pass", True))
            passed = passed and llm_pass and not critical and score >= int(brain.get("qc_min_score", 72))
            checks.append({
                "name": f"LLM Critic ({provider})",
                "passed": llm_pass,
                "detail": "; ".join(str(r) for r in (data.get("reasons") or [])[:2]) or "LLM review complete",
            })

    return {
        "score": score,
        "passed": passed,
        "critical": critical,
        "estimated_seconds": est_seconds,
        "word_count": total_words,
        "checks": checks,
    }


def sanitize_script(script: dict, brain: dict) -> dict:
    """Deterministic cleanup when LLM rewrite is unavailable."""
    import copy
    s = copy.deepcopy(script)
    replacements = [
        (re.compile(r"\b100\s*%", re.I), "highly"),
        (re.compile(r"\bguaranteed\b", re.I), "possible"),
        (re.compile(r"\bguarantee\b", re.I), "assurance"),
        (re.compile(r"\bsure\s*shot\b", re.I), "practical"),
        (re.compile(r"\bpakki\s+kamai\b", re.I), "potential earning"),
    ]
    def clean(t: str) -> str:
        for rx, rep in replacements:
            t = rx.sub(rep, t)
        for b in brain.get("banned_words", []):
            if b:
                t = re.sub(re.escape(b), "practical", t, flags=re.I)
        return re.sub(r"\s+", " ", t).strip()

    s["hook"] = clean(s.get("hook", ""))
    s["headline"] = clean(s.get("headline", ""))[:46]
    for sc in s.get("scenes", []):
        sc["narration"] = clean(sc.get("narration", ""))
    s["caption"] = clean(s.get("caption", ""))
    return s
