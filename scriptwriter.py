import re

from .llm import complete_json

SYSTEM_PROMPT = """You are Denza Brain, a senior short-form video scriptwriter and fact-careful editor.
Return ONLY valid JSON with this exact schema:
{
  "topic": "short topic label",
  "headline": "on-screen banner text, 3 to 7 words, punchy, max 48 chars",
  "hook": "spoken opening hook, 8 to 14 words, strong curiosity without fake promises",
  "scenes": [
    {"narration": "one or two short spoken sentences", "visual_query": "english stock footage search keywords", "on_screen": "2-4 word label"}
  ],
  "caption": "Instagram/YouTube caption in requested language, 2 short paragraphs, CTA included",
  "hashtags": ["tag1", "tag2", "tag3", "tag4", "tag5"],
  "sources": ["source url if provided"]
}
Rules:
- Write narration in the requested language (for 'hinglish': natural Roman Hinglish using Latin alphabet, mix Hindi and English naturally like Indian creators speak).
- 4 to 6 scenes. Total spoken words across ALL scenes (including hook as scene 0 narration) must fit target_duration_sec at ~2.5 words/sec. Keep scene 0 narration equal to hook.
- First scene must have narration equal to hook (or hook + one short line) so hook is spoken immediately.
- Never invent specific view counts, revenue numbers, release dates or '100% guaranteed' claims. If source summary gives a number, attribute it ('Report ke mutabik...').
- Avoid banned_words strictly. Avoid clickbait lies; keep high curiosity through specific insight.
"""


def normalize_script(raw: dict, topic_info: dict, brain: dict) -> dict:
    lang = brain.get("language", "hinglish")
    scenes_in = raw.get("scenes") or []
    scenes = []
    for s in scenes_in:
        if not isinstance(s, dict):
            continue
        narration = str(s.get("narration", "")).strip()
        if not narration:
            continue
        scenes.append({
            "narration": narration,
            "visual_query": str(s.get("visual_query") or topic_info.get("title") or brain.get("niche", "technology"))[:120],
            "on_screen": str(s.get("on_screen") or "").strip()[:32],
        })
    hook = str(raw.get("hook") or (scenes[0]["narration"] if scenes else topic_info["title"])).strip()
    if scenes and scenes[0]["narration"].lower()[:20] != hook.lower()[:20]:
        scenes.insert(0, {
            "narration": hook,
            "visual_query": f"{topic_info.get('title', 'technology')} breaking tech",
            "on_screen": "NEW UPDATE",
        })
    if not scenes:
        scenes = [{"narration": hook, "visual_query": "technology abstract", "on_screen": "INSIGHT"}]
    tags = raw.get("hashtags") or ["ai", "tech", "reels"]
    if isinstance(tags, str):
        tags = [t.strip() for t in tags.split(",") if t.strip()]
    clean_tags = [re.sub(r"[^a-zA-Z0-9_]", "", str(t).lstrip("#")) for t in tags]
    clean_tags = [t for t in clean_tags if t][:8]
    headline_raw = str(raw.get("headline") or topic_info.get("title", "TECH UPDATE")).strip()
    if len(headline_raw) > 46:
        headline_raw = headline_raw[:46].rsplit(" ", 1)[0]
    headline = headline_raw
    return {
        "topic": str(raw.get("topic") or topic_info.get("title", "Topic"))[:120],
        "headline": headline,
        "hook": hook,
        "language": lang,
        "scenes": scenes,
        "caption": str(raw.get("caption") or hook).strip(),
        "hashtags": clean_tags,
        "sources": [s for s in (raw.get("sources") or [topic_info.get("url")]) if s],
    }


def fallback_script(topic_info: dict, brain: dict) -> dict:
    """Zero-key deterministic fallback grounded in the real RSS title/summary."""
    lang = brain.get("language", "hinglish")
    title = topic_info["title"].strip()
    summary = (topic_info.get("summary") or "").strip()
    source_name = topic_info.get("source_name") or "source report"
    short_summary = summary[:210].rsplit(" ", 1)[0] if len(summary) > 210 else summary

    if lang == "english":
        hook = f"New update in {brain.get('niche', 'tech')[:32]} — here is what matters."
        scenes = [
            {"narration": hook, "visual_query": "technology innovation abstract", "on_screen": "BREAKING"},
            {"narration": f"A report is getting attention: {title}.", "visual_query": title[:60], "on_screen": "THE STORY"},
            {"narration": (f"According to {source_name}, {short_summary}." if short_summary else "Details are still developing, so verify the official source before sharing."), "visual_query": "newsroom data screen", "on_screen": "KEY DETAILS"},
            {"narration": "The practical takeaway: test small, verify claims, and do not believe hype without evidence.", "visual_query": "creator workspace laptop", "on_screen": "TAKEAWAY"},
            {"narration": "Follow for honest tech updates and save this for later.", "visual_query": "smartphone social media", "on_screen": "FOLLOW"},
        ]
        caption = f"{title}\n\nQuick breakdown from {source_name}. Verify details from the original link in sources before acting."
    elif lang == "hindi":
        hook = "AI दुनिया में एक नई अपडेट आई है — जानिए असली मामला क्या है।"
        scenes = [
            {"narration": hook, "visual_query": "technology innovation abstract", "on_screen": "नई अपडेट"},
            {"narration": f"रिपोर्ट के अनुसार: {title}।", "visual_query": title[:60], "on_screen": "मुख्य खबर"},
            {"narration": (f"{source_name} के मुताबिक, {short_summary}।" if short_summary else "जानकारी अभी शुरुआती दौर में है, इसलिए पूरी पुष्टि ज़रूरी है।"), "visual_query": "newsroom data screen", "on_screen": "डिटेल्स"},
            {"narration": "समझने की बात यह है — बिना पुख्ता सबूत के किसी दावे पर भरोसा न करें।", "visual_query": "creator workspace laptop", "on_screen": "निष्कर्ष"},
            {"narration": "ऐसी सटीक तकनीकी जानकारी के लिए फॉलो करें और वीडियो सेव करें।", "visual_query": "smartphone social media", "on_screen": "फॉलो करें"},
        ]
        caption = f"{title}\n\n{source_name} के आधार पर संक्षिप्त जानकारी। कृपया निर्णय से पहले मूल स्रोत ज़रूर देखें।"
    else:
        hook = "Tech aur AI mein ek naya update aaya hai — asli baat samajhte hain."
        scenes = [
            {"narration": hook, "visual_query": "technology innovation abstract", "on_screen": "NEW UPDATE"},
            {"narration": f"Samaachar ye hai: {title}.", "visual_query": title[:60], "on_screen": "KHABAR"},
            {"narration": (f"{source_name} ke report ke mutabik, {short_summary}." if short_summary else "Abhi details aana baaki hain, isliye official source se confirm karna zaroori hai."), "visual_query": "newsroom data screen", "on_screen": "DETAILS"},
            {"narration": "Practical baat simple hai — hype par bharosa karne se pehle cheez ko khud test karo aur source verify karo.", "visual_query": "creator workspace laptop", "on_screen": "TAKEAWAY"},
            {"narration": "Aisi seedhi aur verified tech updates ke liye follow karo aur reel save kar lo.", "visual_query": "smartphone social media", "on_screen": "SAVE & FOLLOW"},
        ]
        caption = f"{title}\n\n{source_name} ke aadhar par quick breakdown. Decision se pehle original source bhi check kar lena."

    return normalize_script({
        "topic": title,
        "headline": title if len(title) <= 44 else title[:44].rsplit(" ", 1)[0],
        "hook": hook,
        "scenes": scenes,
        "caption": caption,
        "hashtags": ["tech", "ai", "technews", "creators"],
        "sources": [topic_info["url"]] if topic_info.get("url") else [],
    }, topic_info, brain)


def write_script(topic_info: dict, brain: dict, history: list, feedback: str = "") -> tuple:
    target = int(brain.get("target_duration_sec", 38))
    recent_hooks = [h.get("hook", "") for h in (history or [])[-12:] if h.get("hook")]
    lang = brain.get("language", "hinglish")
    user = (
        f"Niche: {brain.get('niche')}\n"
        f"Language mode: {lang}\n"
        f"Target duration: {target} seconds (~{int(target * 2.5)} spoken words total max)\n"
        f"Tone instructions: {brain.get('custom_instructions', '')}\n"
        f"Banned words/phrases (never use): {', '.join(brain.get('banned_words', []))}\n"
        f"Avoid repeating these recent hooks: {recent_hooks[-8:]}\n"
        f"Source kind: {topic_info.get('kind')}\n"
        f"Topic title: {topic_info.get('title')}\n"
        f"Source summary: {topic_info.get('summary', '')[:900]}\n"
        f"Source name: {topic_info.get('source_name', '')}\n"
        f"Source URL: {topic_info.get('url', '')}\n"
    )
    if feedback:
        user += f"\nPrevious draft failed QC. Fix these exact issues: {feedback}\n"
    data, provider = complete_json(SYSTEM_PROMPT, user)
    if data and (data.get("scenes") or data.get("hook")):
        return normalize_script(data, topic_info, brain), provider
    return fallback_script(topic_info, brain), "fallback"
