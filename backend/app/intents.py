"""Roman Urdu / English intent + entity extraction (rules first).

Day 2 of the plan. Deterministic and testable; the optional Ollama
fallback (llm.py) only runs for messages these rules cannot classify,
and only when JARVIS_OLLAMA=1.
"""
from __future__ import annotations

import re

from .config import find_delivery_area

QUANTITY_WORDS = {
    "ek": 1, "aik": 1, "one": 1,
    "do": 2, "two": 2,
    "teen": 3, "tin": 3, "three": 3,
    "char": 4, "chaar": 4, "four": 4,
    "panch": 5, "paanch": 5, "five": 5,
    "chhe": 6, "six": 6,
    "saat": 7, "seven": 7,
    "aath": 8, "eight": 8,
    "nau": 9, "nine": 9,
    "das": 10, "ten": 10,
}

NOTE_PHRASES = [
    "kam mirchi", "zyada mirchi", "bina mirchi", "mirchi kam", "mirchi zyada",
    "less spicy", "extra spicy", "spicy", "bina pyaaz", "bina pyaz",
    "extra raita", "garam garam",
]

INTENT_KEYWORDS = [
    ("human_request", ["insaan se", "insan se", "bande se", "manager", "owner se",
                       "call karo", "call kar do", "human", "real person"]),
    ("complaint", ["bakwas", "kharab", "complaint", "shikayat", "refund",
                   "bohat late", "bahut late", "gussa", "bekar", "thanda khana"]),
    ("cancel_order", ["cancel", "nahi chahiye", "nahin chahiye", "rehne do",
                      "order khatam", "mat bhejo"]),
    ("view_menu", ["menu", "kya kya hai", "kya milta hai", "items batao",
                   "list bhej", "khana kya hai"]),
    ("delivery_question", ["delivery charges", "delivery charge", "delivery kitne",
                           "kitni dair", "kitna time", "deliver karte",
                           "delivery areas", "kis area", "home delivery"]),
    ("price_question", ["price", "kitne ka", "kitne ki", "rate kya", "rates",
                        "qemat", "daam"]),
    ("confirm_order", ["confirm", "han theek", "haan theek", "theek hai",
                       "ok bhej", "done", "pakka", "yes", "han ji", "haan ji"]),
    ("greeting", ["assalam", "salam", "hello", "hi", "hey", "aoa"]),
]


def normalize(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _quantity_near(normalized: str, start: int, end: int) -> int:
    """Quantity just before the item ('2 chicken biryani', 'do plate biryani')
    or just after it ('chicken biryani 2 plate')."""
    before = normalized[:start].split()[-3:]
    after = normalized[end:].split()[:3]
    for token in reversed(before):
        if token.isdigit():
            return int(token)
        if token in QUANTITY_WORDS:
            return QUANTITY_WORDS[token]
    for token in after:
        if token.isdigit():
            return int(token)
        if token in QUANTITY_WORDS:
            return QUANTITY_WORDS[token]
    return 1


def extract_items(config: dict, text: str) -> list[dict]:
    normalized = normalize(text)
    notes = ", ".join(p for p in NOTE_PHRASES if p in normalized)

    # Longest alias first so "cold drink 1 litre" beats "cold drink".
    candidates = []
    for item in config["menu"]:
        for alias in [item["name"].lower(), *item.get("aliases", [])]:
            candidates.append((len(alias), alias, item))
    candidates.sort(reverse=True)

    found: dict[str, dict] = {}
    claimed: list[tuple[int, int, str]] = []
    for _, alias, item in candidates:
        for match in re.finditer(rf"\b{re.escape(alias)}\b", normalized):
            span = (match.start(), match.end())
            if any(span[0] < c[1] and span[1] > c[0] for c in claimed):
                continue
            # "1 litre cold drink" matches two aliases of the same item
            # side by side; count it once, not twice.
            if any(c[2] == item["id"] and max(c[0] - span[1], span[0] - c[1]) <= 2
                   for c in claimed):
                claimed.append((span[0], span[1], item["id"]))
                continue
            claimed.append((span[0], span[1], item["id"]))
            quantity = _quantity_near(normalized, span[0], span[1])
            item_notes = notes if item.get("category") in ("Biryani", "Karahi", "Fast Food") else ""
            if item["id"] in found:
                found[item["id"]]["quantity"] += quantity
            else:
                found[item["id"]] = {
                    "item_id": item["id"],
                    "quantity": quantity,
                    "notes": item_notes,
                }
    return list(found.values())


def extract_phone(text: str) -> str | None:
    match = re.search(r"(?:\+?92|0)?3\d{2}[\s-]?\d{7}", text)
    return re.sub(r"[\s-]", "", match.group(0)) if match else None


def classify(config: dict, text: str) -> dict:
    normalized = normalize(text)
    items = extract_items(config, text)
    area = find_delivery_area(config, text)

    intent = "other"
    for name, keywords in INTENT_KEYWORDS:
        if any(keyword in normalized for keyword in keywords):
            intent = name
            break

    # Items with no stronger keyword = an order. An explicit price
    # question ("zinger burger price") stays a price question.
    if items and intent in ("other", "greeting", "confirm_order"):
        intent = "order_item"
    # A bare confirm with no items stays confirm_order.
    if intent == "greeting" and items:
        intent = "order_item"

    return {
        "intent": intent,
        "items": items,
        "area": area["area"] if area else None,
        "phone": extract_phone(text),
        "normalized": normalized,
    }
