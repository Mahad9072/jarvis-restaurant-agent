"""Render a vertical demo video of Jarvis working (open source: Pillow + FFmpeg).

Replies in the video come from the real agent code (app.agent.handle_message),
not hand-written text. Run from project root:
    python scripts/make_demo_video.py
Output: demo/jarvis-demo.mp4
"""
import os
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path

os.environ["JARVIS_DB"] = str(Path(tempfile.gettempdir()) / "jarvis-demo-video.db")
Path(os.environ["JARVIS_DB"]).unlink(missing_ok=True)

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from PIL import Image, ImageDraw, ImageFont

from app.agent import handle_message, new_session
from app.config import load_config

ROOT = Path(__file__).resolve().parents[1]
W, H = 720, 1280
BG = (11, 20, 26)
HEADER = (32, 44, 51)
AGENT_BUBBLE = (32, 44, 51)
CUSTOMER_BUBBLE = (0, 92, 75)
GREEN = (0, 168, 132)
TEXT = (233, 237, 239)
MUTED = (134, 150, 160)

FONT = "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf"
FONT_BOLD = "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf"
f_title = ImageFont.truetype(FONT_BOLD, 44)
f_head = ImageFont.truetype(FONT_BOLD, 30)
f_sub = ImageFont.truetype(FONT, 22)
f_msg = ImageFont.truetype(FONT, 25)
f_caption = ImageFont.truetype(FONT_BOLD, 27)
f_small = ImageFont.truetype(FONT, 21)


def wrap(text: str, width: int = 34) -> list[str]:
    lines = []
    for part in text.split("\n"):
        lines.extend(textwrap.wrap(part, width=width) or [""])
    return lines


def bubble_height(lines: list[str]) -> int:
    return len(lines) * 34 + 28


RESTAURANT_NAME = "Demo Biryani House"


def draw_chat(messages: list[tuple[str, str]], caption: str) -> Image.Image:
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    # Header
    d.rectangle([0, 0, W, 110], fill=HEADER)
    d.ellipse([24, 22, 90, 88], fill=GREEN)
    d.text((42, 34), "J", font=f_head, fill=(255, 255, 255))
    d.text((108, 24), RESTAURANT_NAME, font=f_head, fill=TEXT)
    d.text((108, 64), "Jarvis agent • online • demo", font=f_sub, fill=MUTED)

    # Keep only the messages that fit above the caption bar
    rendered = []
    total = 0
    for who, text in reversed(messages):
        lines = wrap(text, 36 if who == "agent" else 30)
        h = bubble_height(lines) + 14
        if total + h > H - 110 - 150 and rendered:
            break
        rendered.append((who, lines, h))
        total += h
    rendered.reverse()

    y = H - 150 - total
    for who, lines, h in rendered:
        width = max(d.textlength(line, font=f_msg) for line in lines) + 36
        width = min(width, 560)
        x = 24 if who == "agent" else W - 24 - width
        fill = AGENT_BUBBLE if who == "agent" else CUSTOMER_BUBBLE
        d.rounded_rectangle([x, y, x + width, y + h - 14], radius=16, fill=fill)
        ty = y + 14
        for line in lines:
            d.text((x + 18, ty), line, font=f_msg, fill=TEXT)
            ty += 34
        y += h

    # Caption bar
    d.rectangle([0, H - 130, W, H], fill=(17, 27, 33))
    cap_lines = wrap(caption, 42)
    ty = H - 130 + (130 - len(cap_lines) * 36) // 2
    for line in cap_lines:
        tw = d.textlength(line, font=f_caption)
        d.text(((W - tw) / 2, ty), line, font=f_caption, fill=GREEN)
        ty += 36
    return img


def draw_title(title: str, subtitle: str) -> Image.Image:
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.ellipse([W // 2 - 70, 360, W // 2 + 70, 500], fill=GREEN)
    d.text((W // 2 - 22, 398), "J", font=ImageFont.truetype(FONT_BOLD, 72), fill=(255, 255, 255))
    for i, line in enumerate(wrap(title, 24)):
        tw = d.textlength(line, font=f_title)
        d.text(((W - tw) / 2, 560 + i * 56), line, font=f_title, fill=TEXT)
    for i, line in enumerate(wrap(subtitle, 38)):
        tw = d.textlength(line, font=f_sub)
        d.text(((W - tw) / 2, 720 + i * 32), line, font=f_sub, fill=MUTED)
    return img


def draw_dashboard(order: dict) -> Image.Image:
    img = Image.new("RGB", (W, H), (17, 27, 33))
    d = ImageDraw.Draw(img)
    d.text((40, 60), "Restaurant Dashboard", font=f_title, fill=TEXT)
    d.text((40, 122), "Order Jarvis se seedha yahan aya", font=f_sub, fill=MUTED)
    d.rounded_rectangle([40, 200, W - 40, 560], radius=20, fill=HEADER)
    d.text((70, 230), f"Order #{order['id']}", font=f_head, fill=GREEN)
    d.rounded_rectangle([W - 220, 228, W - 70, 272], radius=22, fill=GREEN)
    d.text((W - 198, 236), "NEW", font=f_sub, fill=(255, 255, 255))
    y = 300
    for item in order["items"]:
        d.text((70, y), f"{item['quantity']}x {item['name']}", font=f_msg, fill=TEXT)
        d.text((W - 190, y), f"Rs.{item['line_total']}", font=f_msg, fill=TEXT)
        y += 42
    d.text((70, y + 6), f"Delivery ({order['area']})", font=f_msg, fill=MUTED)
    d.text((W - 190, y + 6), f"Rs.{order['delivery_charge']}", font=f_msg, fill=MUTED)
    d.text((70, y + 58), "Total (COD)", font=f_head, fill=TEXT)
    d.text((W - 210, y + 58), f"Rs.{order['total']}", font=f_head, fill=GREEN)
    d.text((40, 620), f"{order['customer_name']} • {order['phone']}", font=f_msg, fill=TEXT)
    d.text((40, 662), order["address"], font=f_msg, fill=MUTED)
    d.text((40, 760), "Roman Urdu order, 24/7 replies,", font=f_caption, fill=GREEN)
    d.text((40, 800), "prices hamesha menu config se.", font=f_caption, fill=GREEN)
    d.text((40, 880), "Jarvis — built fully open source, PKR 0.", font=f_small, fill=MUTED)
    return img


def main() -> None:
    global RESTAURANT_NAME
    config_env = os.environ.get("JARVIS_DEMO_CONFIG")
    config = load_config(Path(config_env)) if config_env else load_config()
    RESTAURANT_NAME = config["name"]
    session = new_session()
    steps = [tuple(step) for step in config.get("demo_steps", [
        ["menu bhej do", "Customer Roman Urdu mein menu mangta hai"],
        ["2 chicken biryani kam mirchi, 1 litre cold drink",
         "Jarvis order samajhta hai: items, quantity, spice note"],
        ["Latifabad Unit 7", "Area se delivery charge khud calculate"],
        ["Ali Demo, 03001234567, House 1 Latifabad Unit 7",
         "Naam, number, address — phir confirmation summary"],
        ["confirm", "Order confirm! Cash on Delivery"],
    ])]

    frames: list[tuple[Image.Image, float]] = []
    frames.append((draw_title("Jarvis", f"{config['name']} ke liye WhatsApp ordering agent\nRoman Urdu • Demo prices, asal menu pilot mein"), 2.2))

    messages: list[tuple[str, str]] = [
        ("agent", "Assalam-o-Alaikum! Main Jarvis hoon. 'menu' likhein ya seedha order likh dein.")
    ]
    order = None
    for user_text, caption in steps:
        messages.append(("customer", user_text))
        frames.append((draw_chat(messages, caption), 1.6))
        result = handle_message(config, session, user_text)
        messages.append(("agent", result["reply"]))
        frames.append((draw_chat(messages, caption), 3.2 if len(result["reply"]) > 220 else 2.4))
        if result["order_id"]:
            from app import db
            order = db.get_order(result["order_id"])

    if order:
        frames.append((draw_dashboard(order), 3.5))
    frames.append((draw_title("Jarvis", "Restaurants ke missed WhatsApp orders\nab miss nahi honge."), 2.4))

    out_dir = ROOT / "demo"
    out_dir.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        concat = []
        for i, (frame, seconds) in enumerate(frames):
            path = Path(tmp) / f"frame_{i:03d}.png"
            frame.save(path)
            concat.append(f"file '{path}'\nduration {seconds}")
        concat.append(f"file '{Path(tmp) / f'frame_{len(frames)-1:03d}.png'}'")
        list_file = Path(tmp) / "frames.txt"
        list_file.write_text("\n".join(concat))
        out = out_dir / os.environ.get("JARVIS_DEMO_OUT", "jarvis-demo.mp4")
        subprocess.run(
            ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(list_file),
             "-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-r", "30",
             "-movflags", "+faststart", str(out)],
            check=True, capture_output=True, text=True,
        )
    print(f"video written: {out} ({out.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
