import os
from dotenv import load_dotenv

load_dotenv()

PAGE_TOKEN = os.getenv("PAGE_TOKEN", "")
VERIFY_TOKEN = os.getenv("VERIFY_TOKEN", "")
APP_SECRET = os.getenv("APP_SECRET", "")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "claude-sonnet-4-6")

DATABASE_URL = os.getenv("DATABASE_URL", "hotel_chatbot.db")
KNOWLEDGE_BASE_DIR = os.getenv("KNOWLEDGE_BASE_DIR", "knowledge_base")

BASE_URL = os.getenv("BASE_URL", "https://yourdomain.com")  # for confirmation links
FB_API_VERSION = "v21.0"
FB_GRAPH_URL = f"https://graph.facebook.com/{FB_API_VERSION}"

# Handover Protocol: Facebook Page Inbox app ID
PAGE_INBOX_APP_ID = "263902037430900"
