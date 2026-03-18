"""
Facebook Messenger Send API wrapper.
All calls are async (uses httpx).
"""
import logging
import httpx

from config import PAGE_TOKEN, FB_GRAPH_URL, PAGE_INBOX_APP_ID

log = logging.getLogger(__name__)
_client = httpx.AsyncClient(timeout=10)

# Messenger giới hạn text message tối đa 2000 ký tự
_MAX_TEXT_LEN = 2000


async def _post(endpoint: str, payload: dict) -> dict | None:
    """
    Gọi Facebook Graph API. Trả về JSON response hoặc None nếu lỗi.
    KHÔNG raise exception để tránh crash toàn bộ request.
    """
    url = f"{FB_GRAPH_URL}/{endpoint}"
    try:
        resp = await _client.post(url, json=payload, params={"access_token": PAGE_TOKEN})
        if resp.is_error:
            log.error("[messenger] %s %s — %s", resp.status_code, endpoint, resp.text)
            return None
        return resp.json()
    except httpx.RequestError as e:
        log.error("[messenger] Network error calling %s: %s", endpoint, e)
        return None


async def send_text(recipient_id: str, text: str):
    # Cắt bớt nếu vượt giới hạn Facebook (2000 ký tự)
    if len(text) > _MAX_TEXT_LEN:
        log.warning("[messenger] Text truncated from %d to %d chars", len(text), _MAX_TEXT_LEN)
        text = text[:_MAX_TEXT_LEN - 3] + "..."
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
    Button template giới hạn text 640 ký tự — fallback về send_text nếu dài hơn.
    """
    if len(text) > 640:
        await send_text(recipient_id, text)
        return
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
    # Typing indicator không quan trọng — bỏ qua lỗi hoàn toàn
    await _post("me/messages", {
        "recipient": {"id": recipient_id},
        "sender_action": "typing_on",
    })


async def pass_thread_to_inbox(recipient_id: str, metadata: str = "") -> bool:
    """
    Handover Protocol: chuyển conversation sang Page Inbox.
    Trả về True nếu thành công, False nếu thất bại (app chưa cấu hình Handover).
    Yêu cầu: App phải là Primary Receiver trong Facebook App → Messenger Settings → Handover Protocol.
    """
    result = await _post("me/pass_thread_control", {
        "recipient": {"id": recipient_id},
        "target_app_id": PAGE_INBOX_APP_ID,
        "metadata": metadata,
    })
    if result is None:
        log.warning(
            "[messenger] pass_thread_control failed for %s. "
            "Check: App is Primary Receiver in Handover Protocol settings.",
            recipient_id,
        )
        return False
    return True


async def take_thread_control(recipient_id: str, metadata: str = ""):
    """Bot lấy lại quyền kiểm soát conversation từ inbox."""
    await _post("me/take_thread_control", {
        "recipient": {"id": recipient_id},
        "metadata": metadata,
    })


async def send_bubbles(recipient_id: str, text: str):
    """
    Tách text theo ---SPLIT--- và gửi thành nhiều bubble riêng biệt.
    Lỗi ở 1 bubble không ảnh hưởng các bubble còn lại.
    """
    parts = [p.strip() for p in text.split("---SPLIT---") if p.strip()]
    for part in parts:
        await send_text(recipient_id, part)
