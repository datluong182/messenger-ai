import json
import uuid
import asyncpg
from datetime import datetime
from typing import Optional

from config import DATABASE_URL
from db.models import Conversation, Booking

CREATE_CONVERSATIONS = """
CREATE TABLE IF NOT EXISTS conversations (
    sender_id TEXT PRIMARY KEY,
    history   TEXT NOT NULL DEFAULT '[]',
    state     TEXT NOT NULL DEFAULT 'bot',
    updated_at TEXT
);
"""

CREATE_BOOKINGS = """
CREATE TABLE IF NOT EXISTS bookings (
    id                TEXT PRIMARY KEY,
    sender_id         TEXT NOT NULL,
    guest_name        TEXT NOT NULL,
    phone             TEXT NOT NULL,
    email             TEXT,
    checkin_date      TEXT NOT NULL,
    checkout_date     TEXT NOT NULL,
    room_type         TEXT NOT NULL,
    status            TEXT NOT NULL DEFAULT 'pending',
    confirmation_link TEXT,
    created_at        TEXT
);
"""

_pool: Optional[asyncpg.Pool] = None


async def get_pool() -> asyncpg.Pool:
    global _pool
    if _pool is None:
        _pool = await asyncpg.create_pool(DATABASE_URL)
    return _pool


async def init_db():
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(CREATE_CONVERSATIONS)
        await conn.execute(CREATE_BOOKINGS)


# ── Conversation ──────────────────────────────────────────────────────────────

async def get_conversation(sender_id: str) -> Conversation:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT sender_id, history, state, updated_at FROM conversations WHERE sender_id = $1",
            sender_id,
        )
        if row:
            return Conversation(
                sender_id=row["sender_id"],
                history=json.loads(row["history"]),
                state=row["state"],
                updated_at=row["updated_at"],
            )
        return Conversation(sender_id=sender_id)


async def save_conversation(conv: Conversation):
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            """
            INSERT INTO conversations (sender_id, history, state, updated_at)
            VALUES ($1, $2, $3, $4)
            ON CONFLICT (sender_id) DO UPDATE SET
                history    = EXCLUDED.history,
                state      = EXCLUDED.state,
                updated_at = EXCLUDED.updated_at
            """,
            conv.sender_id,
            json.dumps(conv.history, ensure_ascii=False),
            conv.state,
            datetime.utcnow().isoformat(),
        )


async def set_conversation_state(sender_id: str, state: str):
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            "UPDATE conversations SET state = $1, updated_at = $2 WHERE sender_id = $3",
            state,
            datetime.utcnow().isoformat(),
            sender_id,
        )


# ── Bookings ──────────────────────────────────────────────────────────────────

async def create_booking(
    sender_id: str,
    guest_name: str,
    phone: str,
    checkin_date: str,
    checkout_date: str,
    room_type: str,
    email: Optional[str] = None,
) -> Booking:
    booking_id = "BK" + uuid.uuid4().hex[:8].upper()
    now = datetime.utcnow().isoformat()
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            """
            INSERT INTO bookings
                (id, sender_id, guest_name, phone, email, checkin_date, checkout_date, room_type, status, created_at)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, 'pending', $9)
            """,
            booking_id, sender_id, guest_name, phone, email, checkin_date, checkout_date, room_type, now,
        )
    return Booking(
        id=booking_id,
        sender_id=sender_id,
        guest_name=guest_name,
        phone=phone,
        email=email,
        checkin_date=checkin_date,
        checkout_date=checkout_date,
        room_type=room_type,
        created_at=now,
    )


async def get_booking(booking_code: str) -> Optional[Booking]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT id, sender_id, guest_name, phone, email, checkin_date, checkout_date, room_type, status, confirmation_link, created_at FROM bookings WHERE id = $1",
            booking_code,
        )
        if not row:
            return None
        return Booking(
            id=row["id"], sender_id=row["sender_id"], guest_name=row["guest_name"],
            phone=row["phone"], email=row["email"], checkin_date=row["checkin_date"],
            checkout_date=row["checkout_date"], room_type=row["room_type"],
            status=row["status"], confirmation_link=row["confirmation_link"],
            created_at=row["created_at"],
        )


async def set_confirmation_link(booking_id: str, link: str):
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            "UPDATE bookings SET confirmation_link = $1, status = 'pending' WHERE id = $2",
            link, booking_id,
        )


async def confirm_booking(booking_id: str):
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            "UPDATE bookings SET status = 'confirmed' WHERE id = $1",
            booking_id,
        )


async def list_bookings(status: Optional[str] = None) -> list[Booking]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        if status:
            rows = await conn.fetch(
                "SELECT id, sender_id, guest_name, phone, email, checkin_date, checkout_date, room_type, status, confirmation_link, created_at FROM bookings WHERE status = $1 ORDER BY created_at DESC",
                status,
            )
        else:
            rows = await conn.fetch(
                "SELECT id, sender_id, guest_name, phone, email, checkin_date, checkout_date, room_type, status, confirmation_link, created_at FROM bookings ORDER BY created_at DESC"
            )
        return [
            Booking(
                id=r["id"], sender_id=r["sender_id"], guest_name=r["guest_name"],
                phone=r["phone"], email=r["email"], checkin_date=r["checkin_date"],
                checkout_date=r["checkout_date"], room_type=r["room_type"],
                status=r["status"], confirmation_link=r["confirmation_link"],
                created_at=r["created_at"],
            )
            for r in rows
        ]
