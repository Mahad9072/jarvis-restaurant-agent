"""Cart maths. Deterministic and config-driven: no LLM touches money."""
from __future__ import annotations

from .config import find_delivery_area, menu_by_id


class CartError(ValueError):
    pass


def price_cart(config: dict, items: list[dict], area_text: str | None = None) -> dict:
    """Price a cart.

    items: [{"item_id": "chicken_biryani", "quantity": 2, "notes": "kam mirchi"}]
    Returns line items, subtotal, delivery charge and total (PKR ints).
    """
    if not items:
        raise CartError("cart is empty")

    menu = menu_by_id(config)
    lines = []
    subtotal = 0

    for entry in items:
        item_id = entry.get("item_id")
        quantity = entry.get("quantity", 1)
        if item_id not in menu:
            raise CartError(f"unknown menu item: {item_id}")
        if not isinstance(quantity, int) or quantity < 1 or quantity > 50:
            raise CartError(f"invalid quantity for {item_id}: {quantity}")

        item = menu[item_id]
        if not item.get("available", True):
            raise CartError(f"{item['name']} is not available")

        line_total = item["price"] * quantity
        subtotal += line_total
        lines.append(
            {
                "item_id": item_id,
                "name": item["name"],
                "unit_price": item["price"],
                "quantity": quantity,
                "notes": entry.get("notes", ""),
                "line_total": line_total,
            }
        )

    if subtotal < config["minimum_order"]:
        raise CartError(
            f"minimum order is Rs.{config['minimum_order']}, cart is Rs.{subtotal}"
        )

    delivery_charge = 0
    area_name = None
    if area_text:
        area = find_delivery_area(config, area_text)
        if area is None:
            raise CartError(f"delivery not available in: {area_text}")
        delivery_charge = area["charge"]
        area_name = area["area"]

    return {
        "lines": lines,
        "subtotal": subtotal,
        "delivery_area": area_name,
        "delivery_charge": delivery_charge,
        "total": subtotal + delivery_charge,
        "currency": config.get("currency", "PKR"),
    }
