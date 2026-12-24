"""Day 2-3 tests: Roman Urdu intents (50+ phrases) + full chat flows."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.agent import handle_message, new_session
from app.config import load_config
from app.intents import classify

PHRASES = [
    ("menu bhej do", "view_menu"), ("bhai menu hai", "view_menu"),
    ("kya kya hai aap ke paas", "view_menu"), ("menu dikhao", "view_menu"),
    ("items batao", "view_menu"),
    ("2 chicken biryani", "order_item"), ("do plate beef biryani", "order_item"),
    ("ek zinger burger chahiye", "order_item"), ("chicken roll 3", "order_item"),
    ("1 litre cold drink", "order_item"), ("masala fries aur raita", "order_item"),
    ("teen chicken biryani kam mirchi", "order_item"),
    ("chicken karahi half kar do", "order_item"), ("2 can cold drink", "order_item"),
    ("biryani kitne ki hai", "price_question"), ("zinger burger price", "price_question"),
    ("chicken karahi ka rate kya hai", "price_question"),
    ("delivery charges kitne hain", "delivery_question"),
    ("kitni dair lagegi delivery mein", "delivery_question"),
    ("home delivery hai", "delivery_question"),
    ("kis area mein deliver karte ho", "delivery_question"),
    ("confirm", "confirm_order"), ("han theek hai", "confirm_order"),
    ("pakka order hai", "confirm_order"), ("yes confirm kar do", "confirm_order"),
    ("cancel kar do", "cancel_order"), ("nahi chahiye ab", "cancel_order"),
    ("rehne do bhai", "cancel_order"), ("order cancel", "cancel_order"),
    ("khana bakwas tha", "complaint"), ("bohat late delivery hui", "complaint"),
    ("refund chahiye complaint hai", "complaint"), ("khana kharab nikla", "complaint"),
    ("insaan se baat karni hai", "human_request"),
    ("manager se baat karao", "human_request"), ("call karo mujhe", "human_request"),
    ("assalam o alaikum", "greeting"), ("hello", "greeting"), ("salam bhai", "greeting"),
    ("2 chicken biryani aur 1 litre cold drink", "order_item"),
    ("ek beef biryani zyada mirchi", "order_item"),
    ("char chicken roll", "order_item"), ("panch masala fries", "order_item"),
    ("cold drink can kitne ka hai", "price_question"),
    ("delivery charge latifabad ka", "delivery_question"),
    ("menu aur prices bhej do", "view_menu"),
    ("order confirm hai", "confirm_order"),
    ("mat bhejo cancel hai", "cancel_order"),
    ("thanda khana bheja tha", "complaint"),
    ("owner se baat karni hai", "human_request"),
    ("do zinger burger aur do fries", "order_item"),
    ("raita bhi add kar do", "order_item"),
]


class TestIntents(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = load_config()

    def test_50_roman_urdu_phrases(self):
        self.assertGreaterEqual(len(PHRASES), 50)
        for text, expected in PHRASES:
            with self.subTest(text=text):
                self.assertEqual(classify(self.config, text)["intent"], expected)

    def test_item_quantity_extraction(self):
        result = classify(self.config, "2 chicken biryani kam mirchi, 1 litre cold drink")
        items = {i["item_id"]: i for i in result["items"]}
        self.assertEqual(items["chicken_biryani"]["quantity"], 2)
        self.assertIn("kam mirchi", items["chicken_biryani"]["notes"])
        self.assertEqual(items["cold_drink_1l"]["quantity"], 1)

    def test_word_quantities(self):
        result = classify(self.config, "do plate beef biryani")
        self.assertEqual(result["items"][0]["quantity"], 2)


class TestAgentFlows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = load_config()
        cls.tmp = tempfile.TemporaryDirectory()
        os.environ["JARVIS_DB"] = str(Path(cls.tmp.name) / "agent-test.db")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()
        os.environ.pop("JARVIS_DB", None)

    def test_full_order_flow(self):
        session = new_session()
        r = handle_message(self.config, session, "menu bhej do")
        self.assertIn("Chicken Biryani", r["reply"])

        r = handle_message(self.config, session, "2 chicken biryani kam mirchi, 1 litre cold drink")
        self.assertIn("Rs.880", r["reply"])
        self.assertIn("kis area", r["reply"])

        r = handle_message(self.config, session, "Latifabad Unit 7")
        self.assertIn("Total: Rs.980", r["reply"])

        r = handle_message(self.config, session, "Ali Demo, 03001234567, House 1 Latifabad Unit 7")
        self.assertEqual(r["state"], "awaiting_confirmation")
        self.assertIn("confirm", r["reply"])

        r = handle_message(self.config, session, "confirm")
        self.assertEqual(r["state"], "completed")
        self.assertIsNotNone(r["order_id"])
        self.assertIn("Rs.980", r["reply"])

    def test_cancel_and_handoff(self):
        session = new_session()
        handle_message(self.config, session, "2 zinger burger")
        r = handle_message(self.config, session, "cancel kar do")
        self.assertEqual(r["cart"], [])

        session = new_session()
        r = handle_message(self.config, session, "khana bakwas tha, complaint hai")
        self.assertEqual(r["state"], "human_handoff")

    def test_unknown_message_fallback(self):
        session = new_session()
        r = handle_message(self.config, session, "cricket match kab hai")
        self.assertIn("menu", r["reply"])


if __name__ == "__main__":
    unittest.main()
