import json
import os
import re

from .util import http_session


def extract_json(text: str):
    if not text:
        return None
    cleaned = re.sub(r"```(?:json)?", "", text, flags=re.I).replace("```", "").strip()
    try:
        return json.loads(cleaned)
    except Exception:
        pass
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end > start:
        chunk = cleaned[start:end + 1]
        try:
            return json.loads(chunk)
        except Exception:
            chunk = re.sub(r",\s*([}\]])", r"\1", chunk)
            try:
                return json.loads(chunk)
            except Exception:
                return None
    return None


def gemini_json(system: str, user: str, temperature: float = 0.7, max_tokens: int = 2200):
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        return None
    configured = os.environ.get("GEMINI_MODEL", "").strip()
    models = []
    for m in ([configured] if configured else []) + ["gemini-2.5-flash", "gemini-2.0-flash"]:
        if m and m not in models:
            models.append(m)
    sess = http_session()
    for model in models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
        payload = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": max_tokens,
                "responseMimeType": "application/json",
            },
        }
        try:
            r = sess.post(url, json=payload, timeout=60)
            if r.status_code in (400, 404):
                continue
            if r.status_code == 429:
                continue
            r.raise_for_status()
            data = r.json()
            parts = data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
            text = "".join(p.get("text", "") for p in parts)
            parsed = extract_json(text)
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            continue
    return None


def groq_json(system: str, user: str, temperature: float = 0.7, max_tokens: int = 2200):
    key = os.environ.get("GROQ_API_KEY", "").strip()
    if not key:
        return None
    model = os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile")
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": temperature,
        "max_tokens": max_tokens,
        "response_format": {"type": "json_object"},
    }
    try:
        r = http_session().post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {key}"},
            json=payload,
            timeout=60,
        )
        r.raise_for_status()
        text = r.json()["choices"][0]["message"]["content"]
        parsed = extract_json(text)
        if isinstance(parsed, dict):
            return parsed
    except Exception:
        pass
    return None


def grok_json(system: str, user: str, temperature: float = 0.7, max_tokens: int = 2200):
    """Call xAI's OpenAI-compatible chat completions API when configured."""
    key = os.environ.get("XAI_API_KEY", "").strip()
    if not key:
        return None
    model = os.environ.get("XAI_MODEL", "grok-3-mini").strip()
    if not model:
        return None
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": temperature,
        "max_tokens": max_tokens,
        "response_format": {"type": "json_object"},
    }
    try:
        response = http_session().post(
            "https://api.x.ai/v1/chat/completions",
            headers={"Authorization": f"Bearer {key}"},
            json=payload,
            timeout=60,
        )
        response.raise_for_status()
        parsed = extract_json(response.json()["choices"][0]["message"]["content"])
        if isinstance(parsed, dict):
            return parsed
    except Exception:
        # Provider failures must not interrupt the configured fallback chain.
        return None
    return None


def complete_json(system: str, user: str, temperature: float = 0.7, max_tokens: int = 2200):
    """Returns (data_dict_or_None, provider_name)."""
    data = gemini_json(system, user, temperature, max_tokens)
    if data:
        return data, "gemini"
    data = grok_json(system, user, temperature, max_tokens)
    if data:
        return data, "grok"
    data = groq_json(system, user, temperature, max_tokens)
    if data:
        return data, "groq"
    return None, "fallback"
