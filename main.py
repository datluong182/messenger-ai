"""
FastAPI webhook server for Facebook Messenger Hotel Chatbot.
"""
import hashlib
import hmac
import json
import logging

from fastapi import FastAPI, Request, HTTPException, Query
from fastapi.responses import PlainTextResponse, JSONResponse
from contextlib import asynccontextmanager

from config import VERIFY_TOKEN, APP_SECRET
from db.database import init_db, list_bookings, confirm_booking
from bot import messenger
from bot.agents.chatbot import process_message

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    log.info("Database initialized.")
    yield


app = FastAPI(title="Hotel Chatbot", lifespan=lifespan)


# ── Webhook verification (GET) ────────────────────────────────────────────────

@app.get("/webhook")
async def verify_webhook(
    hub_mode: str = Query(None, alias="hub.mode"),
    hub_verify_token: str = Query(None, alias="hub.verify_token"),
    hub_challenge: str = Query(None, alias="hub.challenge"),
):
    if hub_mode == "subscribe" and hub_verify_token == VERIFY_TOKEN:
        log.info("Webhook verified.")
        return PlainTextResponse(hub_challenge)
    raise HTTPException(status_code=403, detail="Verification failed")


# ── Incoming messages (POST) ──────────────────────────────────────────────────

@app.post("/webhook")
async def receive_webhook(request: Request):
    # 1. Validate X-Hub-Signature-256
    raw_body = await request.body()
    _validate_signature(request, raw_body)

    body = json.loads(raw_body)
    if body.get("object") != "page":
        return JSONResponse({"status": "ignored"})

    for entry in body.get("entry", []):
        for event in entry.get("messaging", []):
            await _handle_event(event)

    return JSONResponse({"status": "ok"})


async def _handle_event(event: dict):
    sender_id = event.get("sender", {}).get("id")
    if not sender_id:
        return

    # Bỏ qua echo từ chính trang
    if event.get("message", {}).get("is_echo"):
        return

    # Tin nhắn văn bản
    if "message" in event:
        text = event["message"].get("text", "")
        if not text:
            # Khách gửi ảnh/sticker/file — bot thông báo giới hạn
            await messenger.send_text(sender_id, "Xin lỗi, hiện tại tôi chỉ hiểu được tin nhắn văn bản. 🙏")
            return

        log.info(f"Message from {sender_id}: {text[:80]}")
        await messenger.send_typing_on(sender_id)
        reply = await process_message(sender_id, text)
        if reply:
            await messenger.send_bubbles(sender_id, reply)

    # Postback (nút bấm)
    elif "postback" in event:
        payload = event["postback"].get("payload", "")
        log.info(f"Postback from {sender_id}: {payload}")
        await messenger.send_typing_on(sender_id)
        reply = await process_message(sender_id, f"[postback:{payload}]")
        if reply:
            await messenger.send_bubbles(sender_id, reply)


def _validate_signature(request: Request, body: bytes):
    if not APP_SECRET:
        return  # Bỏ qua nếu chưa cấu hình (dev mode)
    sig_header = request.headers.get("X-Hub-Signature-256", "")
    if not sig_header.startswith("sha256="):
        raise HTTPException(status_code=403, detail="Missing signature")
    received = sig_header.split("=", 1)[1]
    expected = hmac.new(APP_SECRET.encode(), body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(received, expected):
        raise HTTPException(status_code=403, detail="Invalid signature")


# ── Confirm booking (GET) — khách bấm vào link xác nhận ──────────────────────

@app.get("/confirm/{booking_id}")
async def confirm_booking_endpoint(booking_id: str):
    await confirm_booking(booking_id)
    return JSONResponse({"status": "confirmed", "booking_id": booking_id, "message": "Đặt phòng đã được xác nhận!"})


# ── Admin endpoints ───────────────────────────────────────────────────────────

@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/bookings")
async def get_bookings(status: str = None):
    bookings = await list_bookings(status=status)
    return [vars(b) for b in bookings]
