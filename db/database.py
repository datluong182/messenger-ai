import json
import uuid
import aiosqlite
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


async def init_db():
    async with aiosqlite.connect(DATABASE_URL) as db:
        await db.execute(CREATE_CONVERSATIONS)
        await db.execute(CREATE_BOOKINGS)
        await db.commit()


# ── Conversation ──────────────────────────────────────────────────────────────

async def get_conversation(sender_id: str) -> Conversation:
    async with aiosqlite.connect(DATABASE_URL) as db:
        async with db.execute(
            "SELECT sender_id, history, state, updated_at FROM conversations WHERE sender_id = ?",
            (sender_id,),
        ) as cursor:
            row = await cursor.fetchone()
            if row:
                return Conversation(
                    sender_id=row[0],
                    history=json.loads(row[1]),
                    state=row[2],
                    updated_at=row[3],
                )
            return Conversation(sender_id=sender_id)


async def save_conversation(conv: Conversation):
    async with aiosqlite.connect(DATABASE_URL) as db:
        await db.execute(
            """
            INSERT INTO conversations (sender_id, history, state, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(sender_id) DO UPDATE SET
                history    = excluded.history,
                state      = excluded.state,
                updated_at = excluded.updated_at
            """,
            (conv.sender_id, json.dumps(conv.history, ensure_ascii=False), conv.state, datetime.utcnow().isoformat()),
        )
        await db.commit()


async def set_conversation_state(sender_id: str, state: str):
    async with aiosqlite.connect(DATABASE_URL) as db:
        await db.execute(
            "UPDATE conversations SET state = ?, updated_at = ? WHERE sender_id = ?",
            (state, datetime.utcnow().isoformat(), sender_id),
        )
        await db.commit()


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
    async with aiosqlite.connect(DATABASE_URL) as db:
        await db.execute(
            """
            INSERT INTO bookings
                (id, sender_id, guest_name, phone, email, checkin_date, checkout_date, room_type, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?)
            """,
            (booking_id, sender_id, guest_name, phone, email, checkin_date, checkout_date, room_type, now),
        )
        await db.commit()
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
    async with aiosqlite.connect(DATABASE_URL) as db:
        async with db.execute(
            "SELECT id, sender_id, guest_name, phone, email, checkin_date, checkout_date, room_type, status, confirmation_link, created_at FROM bookings WHERE id = ?",
            (booking_code,),
        ) as cursor:
            row = await cursor.fetchone()
            if not row:
                return None
            return Booking(
                id=row[0], sender_id=row[1], guest_name=row[2], phone=row[3],
                email=row[4], checkin_date=row[5], checkout_date=row[6],
                room_type=row[7], status=row[8], confirmation_link=row[9], created_at=row[10],
            )


async def set_confirmation_link(booking_id: str, link: str):
    async with aiosqlite.connect(DATABASE_URL) as db:
        await db.execute(
            "UPDATE bookings SET confirmation_link = ?, status = 'pending' WHERE id = ?",
            (link, booking_id),
        )
        await db.commit()


async def confirm_booking(booking_id: str):
    async with aiosqlite.connect(DATABASE_URL) as db:
        await db.execute(
            "UPDATE bookings SET status = 'confirmed' WHERE id = ?",
            (booking_id,),
        )
        await db.commit()


async def list_bookings(status: Optional[str] = None) -> list[Booking]:
    async with aiosqlite.connect(DATABASE_URL) as db:
        if status:
            query = "SELECT id, sender_id, guest_name, phone, email, checkin_date, checkout_date, room_type, status, confirmation_link, created_at FROM bookings WHERE status = ? ORDER BY created_at DESC"
            params = (status,)
        else:
            query = "SELECT id, sender_id, guest_name, phone, email, checkin_date, checkout_date, room_type, status, confirmation_link, created_at FROM bookings ORDER BY created_at DESC"
            params = ()
        async with db.execute(query, params) as cursor:
            rows = await cursor.fetchall()
            return [
                Booking(id=r[0], sender_id=r[1], guest_name=r[2], phone=r[3],
                        email=r[4], checkin_date=r[5], checkout_date=r[6],
                        room_type=r[7], status=r[8], confirmation_link=r[9], created_at=r[10])
                for r in rows
            ]
