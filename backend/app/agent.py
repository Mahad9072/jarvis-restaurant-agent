"""Jarvis conversation state machine (Day 3).

States: browsing -> building_cart -> collecting_details ->
awaiting_confirmation -> completed / human_handoff

All money comes from cart.price_cart (config-driven). Replies are
Roman Urdu templates; the LLM never writes prices or totals.
"""
from __future__ import annotations

import re
import uuid

from . import db
from .cart import CartError, price_cart
from .config import menu_by_id
from .intents import classify, extract_phone
from .llm import ollama_classify


def new_session() -> dict:
    return {
        "id": uuid.uuid4().hex[:12],
        "state": "browsing",
        "cart": {},          # item_id -> {"item_id", "quantity", "notes"}
        "area": None,
        "customer": {},
        "transcript": [],
        "order_id": None,
    }


def menu_text(config: dict) -> str:
    lines = [f"Assalam-o-Alaikum! {config['name']} ka menu:"]
    for item in config["menu"]:
        if item.get("available", True):
            lines.append(f"• {item['name']} — Rs.{item['price']}")
    lines.append(f"Minimum order Rs.{config['minimum_order']}, Cash on Delivery.")
    lines.append("Order karne ke liye item aur quantity likh dein, maslan: 2 chicken biryani")
    return "\n".join(lines)


def delivery_text(config: dict) -> str:
    lines = ["Delivery areas aur charges:"]
    for area in config["delivery_areas"]:
        lines.append(f"• {area['area']} — Rs.{area['charge']}")
    lines.append(f"Delivery time: {config['estimated_delivery_minutes']} minutes.")
    return "\n".join(lines)


def cart_summary(config: dict, session: dict) -> str:
    menu = menu_by_id(config)
    lines = ["Aap ka cart:"]
    subtotal = 0
    for entry in session["cart"].values():
        item = menu[entry["item_id"]]
        line_total = item["price"] * entry["quantity"]
        subtotal += line_total
        note = f" ({entry['notes']})" if entry.get("notes") else ""
        lines.append(f"• {entry['quantity']}x {item['name']}{note} — Rs.{line_total}")
    lines.append(f"Subtotal: Rs.{subtotal}")
    if session["area"]:
        try:
            priced = price_cart(config, list(session["cart"].values()), session["area"])
            lines.append(f"Delivery ({priced['delivery_area']}): Rs.{priced['delivery_charge']}")
            lines.append(f"Total: Rs.{priced['total']}")
        except CartError as exc:
            lines.append(str(exc))
    return "\n".join(lines)


def _reply(session: dict, text: str, intent: str) -> dict:
    session["transcript"].append({"role": "agent", "text": text})
    return {
        "session_id": session["id"],
        "reply": text,
        "intent": intent,
        "state": session["state"],
        "cart": list(session["cart"].values()),
        "area": session["area"],
        "order_id": session["order_id"],
    }


def _parse_details(session: dict, text: str) -> bool:
    """Accept 'Name, 03xx-xxxxxxx, address' or newline-separated details."""
    phone = extract_phone(text)
    if not phone:
        return False
    cleaned = re.sub(r"(?:\+?92|0)?3\d{2}[\s-]?\d{7}", " ", text)
    parts = [p.strip(" ,") for p in re.split(r"[,\n]", cleaned) if p.strip(" ,")]
    if not parts:
        return False
    session["customer"] = {
        "name": parts[0],
        "phone": phone,
        "address": ", ".join(parts[1:]) if len(parts) > 1 else session["area"] or "",
    }
    return bool(session["customer"]["address"])


def handle_message(config: dict, session: dict, text: str) -> dict:
    session["transcript"].append({"role": "customer", "text": text})
    result = classify(config, text)
    intent = result["intent"]
    if intent == "other":
        intent = ollama_classify(text) or "other"

    if session["state"] == "human_handoff":
        return _reply(session, "Aap ka message restaurant team ko bhej diya hai, "
                               "wo jald reply karenge. Shukriya!", intent)

    if intent == "human_request":
        session["state"] = "human_handoff"
        return _reply(session, "Theek hai, main aap ko restaurant team se connect "
                               "kar raha hoon. Thora intezar karein.", intent)

    if intent == "complaint":
        session["state"] = "human_handoff"
        return _reply(session, "Maazrat! Aap ki shikayat note kar li hai aur restaurant "
                               "team ko bhej di hai. Wo aap se rabta karenge.", intent)

    if intent == "cancel_order":
        session["cart"] = {}
        session["state"] = "browsing"
        return _reply(session, "Order cancel kar diya hai. Jab chahen naya order "
                               "kar sakte hain, menu ke liye 'menu' likhein.", intent)

    if intent == "view_menu" or (intent == "greeting" and not session["cart"]):
        return _reply(session, menu_text(config), intent)

    if intent == "delivery_question" and not result["items"]:
        return _reply(session, delivery_text(config), intent)

    if intent == "price_question" and result["items"]:
        menu = menu_by_id(config)
        lines = [f"• {menu[i['item_id']]['name']} — Rs.{menu[i['item_id']]['price']}"
                 for i in result["items"]]
        return _reply(session, "\n".join(lines) + "\nOrder karna hai to quantity likh dein.", intent)

    # Area mentioned (with or without new items)
    if result["area"]:
        session["area"] = result["area"]

    if result["items"]:
        for entry in result["items"]:
            existing = session["cart"].get(entry["item_id"])
            if existing:
                existing["quantity"] += entry["quantity"]
                if entry.get("notes"):
                    existing["notes"] = entry["notes"]
            else:
                session["cart"][entry["item_id"]] = entry
        session["state"] = "building_cart"
        summary = cart_summary(config, session)
        if not session["area"]:
            return _reply(session, summary + "\n\nDelivery kis area mein hai? "
                                             "(Latifabad, Qasimabad, Saddar, Hirabad, Gul Center)", intent)
        session["state"] = "collecting_details"
        return _reply(session, summary + "\n\nOrder confirm karne ke liye apna naam, "
                                         "mobile number aur mukammal address bhej dein.\n"
                                         "Maslan: Ali, 03001234567, House 1, Latifabad Unit 7", intent)

    if session["state"] == "collecting_details" or result["phone"]:
        if _parse_details(session, text):
            if not session["area"]:
                session["state"] = "building_cart"
                return _reply(session, "Shukriya! Delivery kis area mein hai?", intent)
            try:
                priced = price_cart(config, list(session["cart"].values()), session["area"])
            except CartError as exc:
                return _reply(session, f"Maazrat, {exc}. Kuch aur add karna chahenge?", intent)
            session["state"] = "awaiting_confirmation"
            c = session["customer"]
            return _reply(
                session,
                cart_summary(config, session)
                + f"\nNaam: {c['name']}\nNumber: {c['phone']}\nAddress: {c['address']}"
                + f"\nPayment: Cash on Delivery, time: {config['estimated_delivery_minutes']} minutes"
                + "\n\nOrder confirm karne ke liye 'confirm' likhein, cancel ke liye 'cancel'.",
                intent,
            )
        return _reply(session, "Naam, mobile number (03xx-xxxxxxx) aur address "
                               "ek saath bhej dein, maslan: Ali, 03001234567, House 1, Latifabad", intent)

    if intent == "confirm_order":
        if session["state"] == "awaiting_confirmation":
            priced = price_cart(config, list(session["cart"].values()), session["area"])
            order = db.create_order(
                priced, session["customer"],
                transcript=list(session["transcript"]), channel="web_demo",
            )
            session["order_id"] = order["id"]
            session["state"] = "completed"
            return _reply(
                session,
                f"Order confirm ho gaya! Order #{order['id']}, total Rs.{order['total']} "
                f"(Cash on Delivery). Delivery {config['estimated_delivery_minutes']} minutes "
                "mein expected hai. Shukriya!",
                intent,
            )
        if session["cart"] and not session["area"]:
            return _reply(session, "Delivery kis area mein hai? "
                                   "(Latifabad, Qasimabad, Saddar, Hirabad, Gul Center)", intent)
        if session["cart"]:
            session["state"] = "collecting_details"
            return _reply(session, cart_summary(config, session)
                                   + "\n\nNaam, mobile number aur mukammal address bhej dein.", intent)
        return _reply(session, menu_text(config), intent)

    if result["area"] and session["cart"]:
        session["state"] = "collecting_details"
        return _reply(session, cart_summary(config, session)
                               + "\n\nNaam, mobile number aur mukammal address bhej dein.", intent)

    return _reply(
        session,
        "Maazrat, samajh nahi aya. Aap 'menu' likh kar menu dekh sakte hain, "
        "ya order likh dein maslan: 2 chicken biryani, 1 cold drink",
        intent,
    )
