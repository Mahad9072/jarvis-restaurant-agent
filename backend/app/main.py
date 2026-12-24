"""Jarvis restaurant agent — FastAPI app.

Endpoints: WhatsApp-style demo UI at /, chat agent at POST /chat,
health, restaurant info, menu, cart pricing, orders CRUD/dashboard data.
Money logic lives in cart.py; conversation logic in agent.py.
"""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import db
from .agent import handle_message, new_session
from .cart import CartError, price_cart
from .config import load_config

app = FastAPI(title="Jarvis Restaurant Agent", version="0.2.0")
CONFIG = load_config()
SESSIONS: dict[str, dict] = {}
FRONTEND_INDEX = Path(__file__).resolve().parents[2] / "frontend" / "index.html"


class CartItem(BaseModel):
    item_id: str
    quantity: int = Field(default=1, ge=1, le=50)
    notes: str = ""


class PriceRequest(BaseModel):
    items: list[CartItem]
    area: str | None = None


class Customer(BaseModel):
    name: str
    phone: str
    address: str


class OrderRequest(BaseModel):
    items: list[CartItem]
    area: str
    customer: Customer
    transcript: list[dict] = []


class StatusRequest(BaseModel):
    status: str


class ChatRequest(BaseModel):
    message: str
    session_id: str | None = None


@app.get("/")
def demo_ui() -> FileResponse:
    return FileResponse(FRONTEND_INDEX)


@app.post("/chat")
def chat(request: ChatRequest) -> dict:
    session = SESSIONS.get(request.session_id or "")
    if session is None:
        session = new_session()
        SESSIONS[session["id"]] = session
    return handle_message(CONFIG, session, request.message)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "restaurant": CONFIG["name"], "demo": CONFIG.get("demo", False)}


@app.get("/restaurant")
def restaurant() -> dict:
    return {k: CONFIG[k] for k in ("name", "city", "opening_hours", "minimum_order",
                                    "estimated_delivery_minutes", "payment_methods")}


@app.get("/menu")
def menu() -> dict:
    return {"menu": CONFIG["menu"], "delivery_areas": CONFIG["delivery_areas"]}


@app.post("/cart/price")
def cart_price(request: PriceRequest) -> dict:
    try:
        return price_cart(CONFIG, [i.model_dump() for i in request.items], request.area)
    except CartError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/orders", status_code=201)
def create_order(request: OrderRequest) -> dict:
    try:
        priced = price_cart(CONFIG, [i.model_dump() for i in request.items], request.area)
    except CartError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return db.create_order(priced, request.customer.model_dump(), request.transcript)


@app.get("/orders")
def list_orders(status: str | None = None) -> dict:
    return {"orders": db.list_orders(status=status)}


@app.get("/orders/{order_id}")
def get_order(order_id: int) -> dict:
    order = db.get_order(order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="order not found")
    return order


@app.patch("/orders/{order_id}/status")
def update_status(order_id: int, request: StatusRequest) -> dict:
    try:
        order = db.update_order_status(order_id, request.status)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if order is None:
        raise HTTPException(status_code=404, detail="order not found")
    return order
