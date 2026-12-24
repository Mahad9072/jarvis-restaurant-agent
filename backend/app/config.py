"""Load and validate the restaurant config.

Key rule for Jarvis: menu items, prices, delivery charges and timings
always come from this config file, never from an LLM.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config" / "restaurant.json"


def config_path() -> Path:
    return Path(os.environ.get("JARVIS_CONFIG", DEFAULT_CONFIG_PATH))


def load_config(path: Path | None = None) -> dict:
    path = path or config_path()
    with path.open(encoding="utf-8") as f:
        config = json.load(f)
    validate_config(config)
    return config


def validate_config(config: dict) -> None:
    for key in ("name", "menu", "delivery_areas", "minimum_order"):
        if key not in config:
            raise ValueError(f"restaurant config missing '{key}'")

    item_ids = [item["id"] for item in config["menu"]]
    if len(item_ids) != len(set(item_ids)):
        raise ValueError("duplicate menu item id in config")

    for item in config["menu"]:
        if item["price"] <= 0:
            raise ValueError(f"menu item {item['id']} must have a positive price")

    for area in config["delivery_areas"]:
        if area["charge"] < 0:
            raise ValueError(f"delivery area {area['area']} has a negative charge")


def menu_by_id(config: dict) -> dict[str, dict]:
    return {item["id"]: item for item in config["menu"]}


def find_delivery_area(config: dict, text: str) -> dict | None:
    """Match free text like 'Latifabad Unit 7' to a configured delivery area."""
    lowered = text.strip().lower()
    for area in config["delivery_areas"]:
        names = [area["area"].lower(), *area.get("aliases", [])]
        if any(name in lowered for name in names):
            return area
    return None
