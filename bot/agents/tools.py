"""
Tool definitions for Claude + handler functions.
"""
from datetime import date
from typing import Any

from config import BASE_URL
from db import database as db
from bot import messenger


# ── Tool schemas (sent to Claude) ─────────────────────────────────────────────

TOOLS = [
    {
        "name": "check_availability",
        "description": "Kiểm tra phòng còn trống theo ngày và loại phòng. Luôn gọi tool này trước khi báo giá hoặc tạo booking.",
        "input_schema": {
            "type": "object",
            "properties": {
                "checkin_date":  {"type": "string", "description": "Ngày nhận phòng, định dạng YYYY-MM-DD"},
                "checkout_date": {"type": "string", "description": "Ngày trả phòng, định dạng YYYY-MM-DD"},
                "room_type":     {"type": "string", "description": "Loại phòng (Standard, Deluxe, Suite, ...)"},
            },
            "required": ["checkin_date", "checkout_date"],
        },
    },
    {
        "name": "create_booking",
        "description": "Tạo booking sau khi khách đã xác nhận thông tin. Chỉ gọi khi khách đồng ý.",
        "input_schema": {
            "type": "object",
            "properties": {
                "guest_name":    {"type": "string"},
                "phone":         {"type": "string"},
                "email":         {"type": "string"},
                "checkin_date":  {"type": "string", "description": "YYYY-MM-DD"},
                "checkout_date": {"type": "string", "description": "YYYY-MM-DD"},
                "room_type":     {"type": "string"},
            },
            "required": ["guest_name", "phone", "checkin_date", "checkout_date", "room_type"],
        },
    },
    {
        "name": "check_booking_status",
        "description": "Tra cứu trạng thái đặt phòng theo mã booking.",
        "input_schema": {
            "type": "object",
            "properties": {
                "booking_code": {"type": "string", "description": "Mã đặt phòng, ví dụ: BK1A2B3C4D"},
            },
            "required": ["booking_code"],
        },
    },
    {
        "name": "send_confirmation_link",
        "description": "Tạo và gửi link xác nhận đặt phòng tới khách qua Messenger.",
        "input_schema": {
            "type": "object",
            "properties": {
                "booking_id": {"type": "string"},
            },
            "required": ["booking_id"],
        },
    },
    {
        "name": "escalate_to_human",
        "description": "Chuyển cuộc trò chuyện sang nhân viên khi khách yêu cầu gặp người thật.",
        "input_schema": {
            "type": "object",
            "properties": {
                "reason": {"type": "string", "description": "Lý do chuyển sang nhân viên"},
            },
            "required": ["reason"],
        },
    },
]


# ── Tool handlers ─────────────────────────────────────────────────────────────

async def handle_check_availability(inputs: dict, sender_id: str) -> str:
    checkin = inputs["checkin_date"]
    checkout = inputs["checkout_date"]
    room_type = inputs.get("room_type", "")

    # TODO: thay bằng query thực tế từ hệ thống quản lý phòng
    # Hiện tại mock: nếu ngày hợp lệ thì luôn còn phòng
    try:
        ci = date.fromisoformat(checkin)
        co = date.fromisoformat(checkout)
        if co <= ci:
            return "Ngày trả phòng phải sau ngày nhận phòng."
        nights = (co - ci).days
        price_map = {"standard": 800_000, "deluxe": 1_200_000, "suite": 2_500_000}
        unit = price_map.get(room_type.lower(), 1_000_000)
        total = unit * nights
        room_label = room_type if room_type else "tất cả loại phòng"
        return (
            f"Còn phòng {room_label} từ {checkin} đến {checkout} ({nights} đêm). "
            f"Giá ước tính: {unit:,} VNĐ/đêm, tổng {total:,} VNĐ."
        )
    except ValueError:
        return "Định dạng ngày không hợp lệ. Vui lòng dùng YYYY-MM-DD."


async def handle_create_booking(inputs: dict, sender_id: str) -> str:
    booking = await db.create_booking(
        sender_id=sender_id,
        guest_name=inputs["guest_name"],
        phone=inputs["phone"],
        checkin_date=inputs["checkin_date"],
        checkout_date=inputs["checkout_date"],
        room_type=inputs["room_type"],
        email=inputs.get("email"),
    )
    return f"Đặt phòng thành công! Mã booking: {booking.id}"


async def handle_check_booking_status(inputs: dict, sender_id: str) -> str:
    booking = await db.get_booking(inputs["booking_code"])
    if not booking:
        return f"Không tìm thấy booking với mã {inputs['booking_code']}."
    status_map = {"pending": "Chờ xác nhận", "confirmed": "Đã xác nhận", "cancelled": "Đã hủy"}
    status_label = status_map.get(booking.status, booking.status)
    return (
        f"Mã booking: {booking.id}\n"
        f"Khách: {booking.guest_name}\n"
        f"Phòng: {booking.room_type}\n"
        f"Nhận phòng: {booking.checkin_date} | Trả phòng: {booking.checkout_date}\n"
        f"Trạng thái: {status_label}"
    )


async def handle_send_confirmation_link(inputs: dict, sender_id: str) -> str:
    booking_id = inputs["booking_id"]
    link = f"{BASE_URL}/confirm/{booking_id}"
    await db.set_confirmation_link(booking_id, link)
    await messenger.send_button_template(
        recipient_id=sender_id,
        text=f"Vui lòng bấm nút bên dưới để xác nhận đặt phòng (mã: {booking_id}):",
        buttons=[{"type": "web_url", "url": link, "title": "✅ Xác nhận đặt phòng"}],
    )
    return f"Đã gửi link xác nhận tới khách: {link}"


async def handle_escalate_to_human(inputs: dict, sender_id: str) -> str:
    reason = inputs.get("reason", "")
    # DB state được set trước — dù API fail, bot vẫn không reply nữa
    await db.set_conversation_state(sender_id, "human")
    handover_ok = await messenger.pass_thread_to_inbox(sender_id, metadata=reason)
    if handover_ok:
        return "Đã chuyển cuộc trò chuyện sang nhân viên qua Handover Protocol."
    # Handover API chưa cấu hình — bot vẫn im lặng, nhân viên cần vào inbox thủ công
    return "Đã khoá bot cho cuộc trò chuyện này. Nhân viên vui lòng vào Page Inbox để hỗ trợ khách."


# ── Dispatcher ────────────────────────────────────────────────────────────────

HANDLERS: dict[str, Any] = {
    "check_availability":     handle_check_availability,
    "create_booking":         handle_create_booking,
    "check_booking_status":   handle_check_booking_status,
    "send_confirmation_link": handle_send_confirmation_link,
    "escalate_to_human":      handle_escalate_to_human,
}


async def dispatch_tool(tool_name: str, tool_input: dict, sender_id: str) -> str:
    handler = HANDLERS.get(tool_name)
    if not handler:
        return f"Tool '{tool_name}' không tồn tại."
    return await handler(tool_input, sender_id)
