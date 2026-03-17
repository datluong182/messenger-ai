"""
Facebook Messenger Send API wrapper.
All calls are async (uses httpx).
"""
import httpx
from typing import Optional

from config import PAGE_TOKEN, FB_GRAPH_URL, PAGE_INBOX_APP_ID

_client = httpx.AsyncClient(timeout=10)


async def _post(endpoint: str, payload: dict):
    url = f"{FB_GRAPH_URL}/{endpoint}"
    resp = await _client.post(url, json=payload, params={"access_token": PAGE_TOKEN})
    resp.raise_for_status()
    return resp.json()


async def send_text(recipient_id: str, text: str):
    await _post("me/messages", {
        "recipient": {"id": recipient_id},
        "message": {"text": text},
        "messaging_type": "RESPONSE",
    })


async def send_quick_replies(recipient_id: str, text: str, replies: list[dict]):
    """
    replies = [{"title": "Standard", "payload": "ROOM_STANDARD"}, ...]
    """
    quick_replies = [
        {"content_type": "text", "title": r["title"], "payload": r["payload"]}
        for r in replies
    ]
    await _post("me/messages", {
        "recipient": {"id": recipient_id},
        "message": {"text": text, "quick_replies": quick_replies},
        "messaging_type": "RESPONSE",
    })


async def send_button_template(recipient_id: str, text: str, buttons: list[dict]):
    """
    buttons = [{"type": "web_url", "url": "...", "title": "Xác nhận đặt phòng"}, ...]
    """
    await _post("me/messages", {
        "recipient": {"id": recipient_id},
        "message": {
            "attachment": {
                "type": "template",
                "payload": {
                    "template_type": "button",
                    "text": text,
                    "buttons": buttons,
                },
            }
        },
        "messaging_type": "RESPONSE",
    })


async def send_image(recipient_id: str, image_url: str):
    await _post("me/messages", {
        "recipient": {"id": recipient_id},
        "message": {
            "attachment": {
                "type": "image",
                "payload": {"url": image_url, "is_reusable": True},
            }
        },
        "messaging_type": "RESPONSE",
    })


async def send_typing_on(recipient_id: str):
    await _post("me/messages", {
        "recipient": {"id": recipient_id},
        "sender_action": "typing_on",
    })


async def pass_thread_to_inbox(recipient_id: str, metadata: str = ""):
    """Handover Protocol: chuyển conversation sang Page Inbox (nhân viên)."""
    await _post("me/pass_thread_control", {
        "recipient": {"id": recipient_id},
        "target_app_id": PAGE_INBOX_APP_ID,
        "metadata": metadata,
    })


async def take_thread_control(recipient_id: str, metadata: str = ""):
    """Bot lấy lại quyền kiểm soát conversation từ inbox."""
    await _post("me/take_thread_control", {
        "recipient": {"id": recipient_id},
        "metadata": metadata,
    })
