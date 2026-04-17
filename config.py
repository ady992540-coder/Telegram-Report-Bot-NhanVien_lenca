import os
from dotenv import load_dotenv

# Load variables from .env file
load_dotenv()

# Telegram Bot Info
BOT_TOKEN = os.getenv("BOT_TOKEN")
API_ID = int(os.getenv("API_ID"))
API_HASH = os.getenv("API_HASH")

# Google Sheet
SHEET_LINK = os.getenv("SHEET_LINK")
TARGET_SHEET = "update_attendance"

# Reporting Channels
CHANNELS = ["@kenhThuNghiem01",
"@kenhThuNghiem02",
"@kenhThuNghiem03","@xiuche_gaigoi_zaigang_lenca", "@xiuche_gaigoi_zaigang_02"]

# CSV File Path
EMPLOYEE_CSV = "Thông tin Nhân viên - Nhân viên.csv"

# Gemini Keys (Loaded individually from .env)
GEMINI_KEYS = [
    os.getenv("GEMINI_KEY_1"),
    os.getenv("GEMINI_KEY_2"),
    os.getenv("GEMINI_KEY_3"),
    os.getenv("GEMINI_KEY_4")
]

ADMIN_CHAT_ID = os.getenv("ADMIN_CHAT_ID")
