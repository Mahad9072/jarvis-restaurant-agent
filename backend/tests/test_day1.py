"""Day 1 tests: config, cart maths, SQLite orders. Run: python -m unittest discover -s backend/tests"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import db
from app.cart import CartError, price_cart
from app.config import find_delivery_area, load_config


class TestConfigAndCart(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = load_config()

    def test_demo_config_loads(self):
        self.assertTrue(self.config["demo"])
        self.assertGreaterEqual(len(self.config["menu"]), 5)

    def test_example_order_total(self):
        # Plan example: 2x Chicken Biryani (350) + 1L cold drink (180) + Latifabad delivery (100)
        priced = price_cart(
            self.config,
            [
                {"item_id": "chicken_biryani", "quantity": 2, "notes": "kam mirchi"},
                {"item_id": "cold_drink_1l", "quantity": 1},
            ],
            area_text="Latifabad Unit 7",
        )
        self.assertEqual(priced["subtotal"], 880)
        self.assertEqual(priced["delivery_charge"], 100)
        self.assertEqual(priced["total"], 980)
        self.assertEqual(priced["delivery_area"], "Latifabad")

    def test_area_alias_matching(self):
        self.assertEqual(find_delivery_area(self.config, "qasimabad")["charge"], 150)
        self.assertIsNone(find_delivery_area(self.config, "Karachi"))

    def test_unknown_item_rejected(self):
        with self.assertRaises(CartError):
            price_cart(self.config, [{"item_id": "pizza", "quantity": 1}])

    def test_minimum_order_enforced(self):
        with self.assertRaises(CartError):
            price_cart(self.config, [{"item_id": "raita", "quantity": 1}])

    def test_outside_delivery_area_rejected(self):
        with self.assertRaises(CartError):
            price_cart(
                self.config,
                [{"item_id": "chicken_biryani", "quantity": 2}],
                area_text="Karachi",
            )


class TestOrdersDb(unittest.TestCase):
    def test_create_and_update_order(self):
        config = load_config()
        priced = price_cart(
            config,
            [{"item_id": "zinger_burger", "quantity": 1}],
            area_text="Saddar",
        )
        with tempfile.TemporaryDirectory() as tmp:
            db_file = Path(tmp) / "test.db"
            order = db.create_order(
                priced,
                {"name": "Demo Customer", "phone": "03000000000", "address": "Demo address, Saddar"},
                transcript=[{"role": "customer", "text": "1 zinger burger"}],
                path=db_file,
            )
            self.assertEqual(order["status"], "new")
            self.assertEqual(order["total"], 570)

            updated = db.update_order_status(order["id"], "confirmed", path=db_file)
            self.assertEqual(updated["status"], "confirmed")
            self.assertEqual(len(db.list_orders(path=db_file)), 1)


if __name__ == "__main__":
    unittest.main()
