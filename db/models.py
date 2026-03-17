from dataclasses import dataclass, field
from typing import Optional
from datetime import datetime


@dataclass
class Conversation:
    sender_id: str
    history: list = field(default_factory=list)  # [{role, content}]
    state: str = "bot"  # 'bot' | 'human'
    updated_at: Optional[str] = None


@dataclass
class Booking:
    id: str
    sender_id: str
    guest_name: str
    phone: str
    checkin_date: str
    checkout_date: str
    room_type: str
    status: str = "pending"  # 'pending' | 'confirmed' | 'cancelled'
    email: Optional[str] = None
    confirmation_link: Optional[str] = None
    created_at: Optional[str] = None
