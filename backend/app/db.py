"""SQLite storage for demo orders (stdlib only, zero setup)."""
from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "jarvis.db"

ORDER_STATUSES = ("new", "confirmed", "preparing", "delivered", "cancelled", "human_handoff")


def db_path() -> Path:
    return Path(os.environ.get("JARVIS_DB", DEFAULT_DB_PATH))


def connect(path: Path | None = None) -> sqlite3.Connection:
    path = path or db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(path: Path | None = None) -> None:
    with connect(path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_name TEXT NOT NULL,
                phone TEXT NOT NULL,
                address TEXT NOT NULL,
                area TEXT,
                items_json TEXT NOT NULL,
                subtotal INTEGER NOT NULL,
                delivery_charge INTEGER NOT NULL,
                total INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'new',
                channel TEXT NOT NULL DEFAULT 'web_demo',
                transcript_json TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL
            )
            """
        )


def create_order(priced_cart: dict, customer: dict, transcript: list | None = None,
                 channel: str = "web_demo", path: Path | None = None) -> dict:
    init_db(path)
    created_at = datetime.now(timezone.utc).isoformat()
    with connect(path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO orders
                (customer_name, phone, address, area, items_json, subtotal,
                 delivery_charge, total, status, channel, transcript_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'new', ?, ?, ?)
            """,
            (
                customer["name"],
                customer["phone"],
                customer["address"],
                priced_cart.get("delivery_area"),
                json.dumps(priced_cart["lines"]),
                priced_cart["subtotal"],
                priced_cart["delivery_charge"],
                priced_cart["total"],
                channel,
                json.dumps(transcript or []),
                created_at,
            ),
        )
        order_id = cursor.lastrowid
    return get_order(order_id, path=path)


def _row_to_order(row: sqlite3.Row) -> dict:
    order = dict(row)
    order["items"] = json.loads(order.pop("items_json"))
    order["transcript"] = json.loads(order.pop("transcript_json"))
    return order


def get_order(order_id: int, path: Path | None = None) -> dict | None:
    init_db(path)
    with connect(path) as conn:
        row = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    return _row_to_order(row) if row else None


def list_orders(status: str | None = None, path: Path | None = None) -> list[dict]:
    init_db(path)
    with connect(path) as conn:
        if status:
            rows = conn.execute(
                "SELECT * FROM orders WHERE status = ? ORDER BY id DESC", (status,)
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM orders ORDER BY id DESC").fetchall()
    return [_row_to_order(row) for row in rows]


def update_order_status(order_id: int, status: str, path: Path | None = None) -> dict | None:
    if status not in ORDER_STATUSES:
        raise ValueError(f"invalid status: {status}")
    init_db(path)
    with connect(path) as conn:
        conn.execute("UPDATE orders SET status = ? WHERE id = ?", (status, order_id))
    return get_order(order_id, path=path)
