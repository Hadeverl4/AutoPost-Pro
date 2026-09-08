import os
import sys

from dotenv import load_dotenv

# Ensure paths
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(PROJECT_ROOT, ".env"))
UPLOADS_DIR = os.path.join(PROJECT_ROOT, "uploads")
WEB_DIR = os.path.join(PROJECT_ROOT, "web")
LOGS_DIR = os.path.join(PROJECT_ROOT, "logs")
EXCEL_PATH = os.path.join(PROJECT_ROOT, "danh_sach_video.xlsx")
SCREENSHOTS_DIR = os.path.join(PROJECT_ROOT, "screenshots")

# Create necessary directories
os.makedirs(UPLOADS_DIR, exist_ok=True)
os.makedirs(WEB_DIR, exist_ok=True)
os.makedirs(LOGS_DIR, exist_ok=True)
os.makedirs(SCREENSHOTS_DIR, exist_ok=True)

# Add to path so modules can import from engines
sys.path.append(PROJECT_ROOT)

class Config:
    GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
    DATABASE_URL = os.environ.get(
        "DATABASE_URL",
        "postgresql+psycopg://autopost:autopost@127.0.0.1:5432/autopost_pro",
    )
