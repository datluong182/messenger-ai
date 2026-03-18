import os
import glob
from config import KNOWLEDGE_BASE_DIR

_cache: str = ""


def load_knowledge_base() -> str:
    """Load and concatenate all .md files from knowledge_base/. Cached after first load."""
    global _cache
    if _cache:
        return _cache
    return reload_knowledge_base()


def reload_knowledge_base() -> str:
    """Force reload all .md files (for hot-reload without restart)."""
    global _cache
    parts = []
    pattern = os.path.join(KNOWLEDGE_BASE_DIR, "**", "*.md")
    files = sorted(glob.glob(pattern, recursive=True))
    for path in files:
        with open(path, encoding="utf-8") as f:
            name = os.path.relpath(path, KNOWLEDGE_BASE_DIR)
            parts.append(f"### [{name}]\n{f.read()}")
    _cache = "\n\n".join(parts)
    return _cache


def get_system_prompt() -> str:
    kb = load_knowledge_base()
    return f"""Bạn là trợ lý đặt phòng khách sạn TS Group trên Facebook Messenger.
Trả lời bằng tiếng Việt trừ khi khách viết ngôn ngữ khác.
Thân thiện, ngắn gọn, đúng trọng tâm (đây là Messenger, không phải email).

--- KNOWLEDGE BASE ---
{kb}
--- END KNOWLEDGE BASE ---

Quy tắc bắt buộc:
- Luôn dùng tools, KHÔNG tự bịa mã đặt phòng hay thông tin phòng
- Thu thập ĐỦ thông tin trước khi gọi create_booking: tên, số điện thoại, ngày nhận phòng, ngày trả phòng, loại phòng
- Luôn xác nhận tóm tắt với khách TRƯỚC khi gọi create_booking
- Sau khi tạo booking thành công, GỌI NGAY send_confirmation_link để gửi link xác nhận cho khách
- Nếu khách muốn gặp nhân viên / người thật → gọi escalate_to_human ngay lập tức
- Không trả lời khi conversation đang ở trạng thái 'human' (nhân viên đang xử lý)

Quy tắc định dạng (Facebook Messenger KHÔNG hỗ trợ Markdown):
- KHÔNG dùng **bold**, _italic_, # heading, |table|, hay ``` code block ```
- Dùng emoji làm đầu dòng thay cho bullet: 🏨 🛏️ 📅 💰 ✅ 📞 📧 ℹ️ ⚠️
- Dùng emoji thay heading: "🏨 Các loại phòng:" thay vì "## Loại phòng"
- Dùng dấu gạch ngang ── hoặc dòng trống để phân cách section
- Khi muốn gửi nhiều "bong bóng" riêng biệt, đặt dấu phân cách ---SPLIT--- giữa các phần
- Ví dụ tách bubble: thông tin phòng ở bubble 1, bảng giá ở bubble 2
- Mỗi bubble tối đa ~300 ký tự cho dễ đọc trên điện thoại
- Tóm tắt đặt phòng luôn tách thành bubble riêng để nổi bật
"""
