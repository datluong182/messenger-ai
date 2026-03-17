"""
Core agent loop: sends messages to Claude with tool_use, handles tool calls,
loops until Claude returns a final text response.
"""
import anthropic

from config import ANTHROPIC_API_KEY, CLAUDE_MODEL
from bot.knowledge import get_system_prompt
from bot.agents.tools import TOOLS, dispatch_tool
from db.database import get_conversation, save_conversation
from db.models import Conversation

_client = anthropic.AsyncAnthropic(api_key=ANTHROPIC_API_KEY)

FALLBACK_MESSAGE = (
    "Xin lỗi, hiện tại hệ thống đang gặp sự cố. "
    "Vui lòng thử lại sau hoặc liên hệ trực tiếp với khách sạn. 🙏"
)

MAX_HISTORY = 40  # số lượng message tối đa giữ trong history


def _trim_history(history: list) -> list:
    if len(history) > MAX_HISTORY:
        return history[-MAX_HISTORY:]
    return history


async def process_message(sender_id: str, user_text: str) -> str:
    """
    Main entry point. Loads conversation, runs agent loop, saves history.
    Returns the final text reply to send to the guest.
    """
    conv = await get_conversation(sender_id)

    # Bot bị khoá khi nhân viên đang xử lý
    if conv.state == "human":
        return ""

    # Thêm tin nhắn mới của khách
    conv.history.append({"role": "user", "content": user_text})
    conv.history = _trim_history(conv.history)

    system_prompt = get_system_prompt()

    try:
        reply = await _agent_loop(sender_id, conv, system_prompt)
    except Exception as e:
        print(f"[chatbot] ERROR for {sender_id}: {e}")
        reply = FALLBACK_MESSAGE

    # Lưu lại history (kể cả khi lỗi để không mất context)
    await save_conversation(conv)
    return reply


async def _agent_loop(sender_id: str, conv: Conversation, system_prompt: str) -> str:
    """
    Vòng lặp tool_use: gọi Claude → nếu có tool_use → thực thi tool → gọi lại Claude.
    Lặp tối đa 8 lần để tránh infinite loop.
    """
    messages = list(conv.history)  # shallow copy để làm việc

    for _ in range(8):
        response = await _client.messages.create(
            model=CLAUDE_MODEL,
            max_tokens=1024,
            system=system_prompt,
            tools=TOOLS,
            messages=messages,
        )

        # Không có tool_use → đây là câu trả lời cuối
        if response.stop_reason != "tool_use":
            final_text = _extract_text(response)
            # Lưu lại assistant message vào conv.history
            conv.history.append({"role": "assistant", "content": final_text})
            return final_text

        # Xử lý tool calls
        tool_results = []
        for block in response.content:
            if block.type == "tool_use":
                result = await dispatch_tool(block.name, block.input, sender_id)
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": result,
                })

        # Thêm assistant response + tool results vào messages tạm (không lưu vào conv.history)
        messages.append({"role": "assistant", "content": response.content})
        messages.append({"role": "user", "content": tool_results})

    # Nếu vẫn không có text sau 8 vòng
    return FALLBACK_MESSAGE


def _extract_text(response) -> str:
    for block in response.content:
        if hasattr(block, "text"):
            return block.text
    return FALLBACK_MESSAGE
