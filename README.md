# Hotel Chatbot — TS Group

Chatbot Facebook Messenger 24/7 cho khách sạn, tích hợp Claude AI.

## Cài đặt

```bash
cd tsgroup-chatbot
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env
# Điền đầy đủ các biến trong .env
```

## Cấu hình `.env`

| Biến | Mô tả |
|------|-------|
| `PAGE_TOKEN` | Facebook Page Access Token |
| `VERIFY_TOKEN` | Token tự đặt để Facebook xác thực webhook |
| `APP_SECRET` | App Secret từ Facebook Developer Dashboard |
| `ANTHROPIC_API_KEY` | API key của Anthropic |
| `BASE_URL` | Domain công khai (VD: `https://chatbot.yourhotel.com`) |

## Chạy server

```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

Để expose ra ngoài khi dev local, dùng ngrok:
```bash
ngrok http 8000
```
Dán URL ngrok vào Facebook Webhook URL: `https://xxxx.ngrok.io/webhook`

## Cấu hình Facebook Webhook

1. Vào [Meta Developer](https://developers.facebook.com) → App của bạn
2. Messenger → Settings → Webhooks → Edit
3. **Callback URL**: `https://yourdomain.com/webhook`
4. **Verify Token**: giá trị `VERIFY_TOKEN` trong `.env`
5. Subscribe events: `messages`, `messaging_postbacks`
6. Bật **Secondary Receiver** nếu dùng Handover Protocol

## Thêm knowledge base

Tạo file `.md` bất kỳ trong `knowledge_base/` — bot sẽ tự load khi khởi động.

Để reload không cần restart:
```bash
curl -X POST http://localhost:8000/reload-kb
```
(endpoint này cần tự thêm vào `main.py` nếu cần)

## Admin endpoints

| Endpoint | Mô tả |
|----------|-------|
| `GET /health` | Kiểm tra server sống |
| `GET /bookings` | Danh sách tất cả booking |
| `GET /bookings?status=pending` | Lọc theo trạng thái |
| `GET /confirm/{booking_id}` | Xác nhận đặt phòng (khách bấm link) |

## Chạy 24/7 với systemd

```ini
# /etc/systemd/system/hotel-chatbot.service
[Unit]
Description=Hotel Chatbot
After=network.target

[Service]
User=ubuntu
WorkingDirectory=/home/ubuntu/tsgroup-chatbot
ExecStart=/home/ubuntu/tsgroup-chatbot/venv/bin/uvicorn main:app --host 0.0.0.0 --port 8000
Restart=always
EnvironmentFile=/home/ubuntu/tsgroup-chatbot/.env

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl enable hotel-chatbot
sudo systemctl start hotel-chatbot
```

## Cấu trúc thư mục

```
tsgroup-chatbot/
├── main.py                    # FastAPI app, webhook endpoint
├── config.py                  # Env vars
├── requirements.txt
├── .env
├── bot/
│   ├── agents/
│   │   ├── chatbot.py         # Agent loop (tool_use)
│   │   └── tools.py           # Tool definitions + handlers
│   ├── knowledge.py           # Load .md files
│   └── messenger.py           # Facebook Send API wrapper
├── db/
│   ├── database.py            # SQLite queries
│   └── models.py              # Data models
└── knowledge_base/
    ├── faq.md
    └── booking_flow.md
```
