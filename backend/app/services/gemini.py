import hashlib
import json
import time
from collections import defaultdict, deque

from fastapi import HTTPException

from ..config import GEMINI_API_KEY, GEMINI_MODEL
from ..supabase_client import supabase_admin as sb

SYSTEM = (
    "You are an academic analytics assistant inside a college portal. "
    "Use ONLY the data provided. Never invent numbers, names, dates or facts. "
    "Be concise, specific and supportive. Do not diagnose medical or psychological conditions. "
    "Follow the requested output format exactly."
)

LIMIT_PER_HOUR = 30
_calls: dict = defaultdict(deque)
_client = None


class AiUnavailable(Exception):
    pass


def _get_client():
    global _client
    if _client is None:
        if not GEMINI_API_KEY:
            raise AiUnavailable("GEMINI_API_KEY is not set in backend/.env")
        from google import genai
        _client = genai.Client(api_key=GEMINI_API_KEY)
    return _client


def generate(prompt: str, as_json: bool = False) -> str:
    """One raw Gemini call. Returns text or raises AiUnavailable."""
    from google.genai import types

    client = _get_client()
    base = {"system_instruction": SYSTEM, "temperature": 0.4, "max_output_tokens": 1500}
    if as_json:
        base["response_mime_type"] = "application/json"

    for use_thinking_cfg in (True, False):
        cfg = dict(base)
        if use_thinking_cfg:
            cfg["thinking_config"] = types.ThinkingConfig(thinking_budget=0)  # keep it fast and cheap
        try:
            resp = client.models.generate_content(
                model=GEMINI_MODEL, contents=prompt, config=types.GenerateContentConfig(**cfg))
            text = (getattr(resp, "text", None) or "").strip()
            if not text:
                raise AiUnavailable("Gemini returned an empty answer")
            return text
        except AiUnavailable:
            raise
        except Exception as e:
            # If this model does not accept the thinking option, retry once without it.
            if use_thinking_cfg and "thinking" in str(e).lower():
                continue
            raise AiUnavailable(str(e)[:200])
    raise AiUnavailable("Gemini call failed")


def _rate_ok(user_id: str) -> bool:
    q, now = _calls[user_id], time.time()
    while q and now - q[0] > 3600:
        q.popleft()
    if len(q) >= LIMIT_PER_HOUR:
        return False
    q.append(now)
    return True


def _parse(text: str, as_json: bool):
    if not as_json:
        return text
    t = text.strip()
    if t.startswith("```"):
        t = t.strip("`")
        t = t[4:] if t.lower().startswith("json") else t
    try:
        return json.loads(t.strip())
    except Exception:
        raise HTTPException(502, "The AI answer was not in the expected format. Please try again.")


def cached_generate(kind: str, payload: dict, task: str, user_id: str,
                    as_json: bool = False, fresh: bool = False):
    """Returns (data, was_cached). The cache key is a hash of the task and data,
    so identical data never triggers a second API call."""
    prompt = f"{task}\n\nDATA (JSON):\n{json.dumps(payload, default=str)}"
    key = hashlib.sha256(f"{GEMINI_MODEL}|{kind}|{prompt}".encode()).hexdigest()

    if not fresh:
        rows = sb.table("ai_cache").select("content").eq("key", key).limit(1).execute().data
        if rows:
            return _parse(rows[0]["content"], as_json), True

    if not _rate_ok(user_id):
        raise HTTPException(429, "You have reached the AI limit for this hour. Please try again later.")

    try:
        text = generate(prompt, as_json)
    except AiUnavailable as e:
        raise HTTPException(
            503, f"AI is busy or unavailable right now. The rest of the page still works. ({str(e)[:120]})")

    data = _parse(text, as_json)
    sb.table("ai_cache").upsert({"key": key, "kind": kind, "content": text}, on_conflict="key").execute()
    return data, False