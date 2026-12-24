"""Seed clearly-labelled fake demo orders. Run from project root:
    python scripts/seed_demo.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app import db
from app.cart import price_cart
from app.config import load_config

DEMO_ORDERS = [
    (
        [{"item_id": "chicken_biryani", "quantity": 2, "notes": "kam mirchi"},
         {"item_id": "cold_drink_1l", "quantity": 1}],
        "Latifabad Unit 7",
        {"name": "Demo Customer 1", "phone": "03000000001", "address": "Demo House, Latifabad Unit 7"},
    ),
    (
        [{"item_id": "zinger_burger", "quantity": 2}, {"item_id": "fries", "quantity": 1}],
        "Qasimabad",
        {"name": "Demo Customer 2", "phone": "03000000002", "address": "Demo House, Qasimabad"},
    ),
]


def main() -> None:
    config = load_config()
    for items, area, customer in DEMO_ORDERS:
        priced = price_cart(config, items, area)
        order = db.create_order(priced, customer, transcript=[{"role": "system", "text": "demo seed"}])
        print(f"seeded demo order #{order['id']} total Rs.{order['total']} ({order['area']})")


if __name__ == "__main__":
    main()
