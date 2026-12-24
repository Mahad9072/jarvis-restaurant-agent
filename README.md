# Jarvis — WhatsApp Text Agent for Restaurants

Zero-cost, open-source WhatsApp-style ordering agent for local restaurants in
Hyderabad/Karachi. Takes delivery orders by chat in Roman Urdu / English:
menu, cart, area-based delivery charge, customer details, confirmation,
human handoff, and a restaurant order dashboard.

**Rule:** open-source only, PKR 0 spend until a client pays. Demo runs as a
WhatsApp-style web chat (official WhatsApp API only when a client funds it —
no unofficial automation, no ban risk).

## Design principle

Hybrid agent, not pure LLM:
- Rules + conversation state machine handle the order flow (Day 2-3)
- Local LLM via Ollama only understands messy Roman Urdu (Day 4)
- **Menu, prices, delivery charges and timings always come from
  `config/restaurant.json`, never from the LLM**

## Status

- [x] Day 1: repo, restaurant config, FastAPI skeleton, SQLite orders, cart maths + tests
- [x] Day 2: Roman Urdu intent classifier + 50 test phrases
- [x] Day 3: cart state machine + reply templates
- [x] Day 4: Ollama LLM fallback
- [x] Day 5: WhatsApp-style web chat UI (static HTML/JS served by FastAPI; Next.js port later if needed)
- [x] Day 6: restaurant dashboard
- [x] Day 7: demo videos rendered from real agent code (generic + per-restaurant custom demos in demo/); pilot outreach in progress

## How it works

1. Customer sends a Roman Urdu / English message (web demo UI now, official WhatsApp API when a client funds it).
2. `intents.py` classifies it (menu, order, price, delivery, confirm, complaint...) and extracts items, quantities, spice notes, area and phone.
3. `agent.py` runs the conversation state machine: browsing -> cart -> delivery area -> customer details -> confirmation summary -> confirmed order or human handoff.
4. `cart.py` prices everything deterministically from `config/restaurant.json` — the LLM never touches money.
5. Confirmed orders land in SQLite (`db.py`) and appear on the restaurant dashboard with status flow.
6. Complaints and "insaan se baat karni hai" trigger human handoff.

Per-restaurant demos: swap the config (`config/al_fajr_demo.json`, `config/lamoosh_demo.json` — sample demo prices) and re-render with `scripts/make_demo_video.py`.

## Run the demo

```bash
cd jarvis-restaurant-agent
python -m venv .venv
# Windows: .venv\Scripts\activate   |   Linux/macOS: source .venv/bin/activate
pip install -r backend/requirements.txt
python scripts/seed_demo.py
uvicorn app.main:app --app-dir backend --reload
```

Then open http://127.0.0.1:8000 — WhatsApp-style chat on the left,
restaurant dashboard on the right. Use the quick-reply chips for the
full demo order, or type Roman Urdu yourself. API docs: `/docs`.

Optional Ollama fallback for unclassified messages:
`JARVIS_OLLAMA=1 JARVIS_OLLAMA_MODEL=qwen2.5:3b uvicorn app.main:app --app-dir backend`
(requires a local Ollama server; off by default, demo works without it).

## Tests

```bash
python -m unittest discover -s backend/tests -v
```

## Layout

```
config/restaurant.json   demo restaurant: menu, prices, delivery areas (swap per client)
backend/app/config.py    config loading/validation, delivery-area matching
backend/app/cart.py      deterministic cart pricing (no LLM touches money)
backend/app/db.py        SQLite orders storage
backend/app/intents.py   Roman Urdu intent + item/quantity extraction (rules)
backend/app/agent.py     conversation state machine + reply templates
backend/app/llm.py       optional Ollama intent fallback (off by default)
backend/app/main.py      FastAPI endpoints + demo UI serving
backend/tests/           13 tests incl. 50+ Roman Urdu phrases + full order flow
scripts/seed_demo.py     fake demo orders (labelled demo, no real customer data)
frontend/index.html      WhatsApp-style chat UI + restaurant dashboard
docs/                    demo script + pilot outreach template
```

## Stack (all open source / free)

Python + FastAPI, SQLite → PostgreSQL, static HTML/CSS/JS demo UI
(Next.js port later if a client needs it), Ollama (small Qwen/Llama),
faster-whisper + Piper for later voice add-on. See `LICENSES.md`.
