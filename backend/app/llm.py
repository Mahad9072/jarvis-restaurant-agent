"""Optional Ollama fallback (Day 4). Off by default.

Enable with JARVIS_OLLAMA=1 and a local Ollama server. The LLM only
classifies intent for messages the rules miss; it never sets prices,
totals, or order details. Any failure returns None and the agent uses
its template fallback reply.
"""
from __future__ import annotations

import json
import os
import urllib.request

VALID_INTENTS = {
    "view_menu", "order_item", "price_question", "delivery_question",
    "confirm_order", "cancel_order", "complaint", "human_request",
    "greeting", "other",
}


def ollama_classify(text: str) -> str | None:
    if os.environ.get("JARVIS_OLLAMA") != "1":
        return None
    model = os.environ.get("JARVIS_OLLAMA_MODEL", "qwen2.5:3b")
    prompt = (
        "Classify this restaurant customer message into exactly one intent: "
        + ", ".join(sorted(VALID_INTENTS))
        + f". Reply with only the intent word.\nMessage: {text}"
    )
    payload = json.dumps(
        {"model": model, "prompt": prompt, "stream": False}
    ).encode()
    request = urllib.request.Request(
        "http://127.0.0.1:11434/api/generate",
        data=payload,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            answer = json.loads(response.read())["response"].strip().lower()
    except Exception:
        return None
    return answer if answer in VALID_INTENTS else None
