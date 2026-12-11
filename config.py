import os
from dotenv import load_dotenv

# Load variables from .env file
load_dotenv()

# Telegram Bot Info
BOT_TOKEN = os.getenv("BOT_TOKEN")

# Đề phòng trước: Tránh lỗi int() khi biến môi trường bị trống hoặc chưa load kịp
API_ID_RAW = os.getenv("API_ID")
API_ID = int(API_ID_RAW) if API_ID_RAW and API_ID_RAW.isdigit() else 0
API_HASH = os.getenv("API_HASH")

# Google Sheet
SHEET_LINK = os.getenv("SHEET_LINK")
TARGET_SHEET = "update_attendance"
EMPLOYEE_TAB = "Nhân viên"

# Reporting Channels
CHANNELS = ["-1004226779834"]

# Không dùng nữa: dữ liệu nhân viên đọc trực tiếp từ tab EMPLOYEE_TAB.
# Giữ lại để tránh lỗi nếu còn file cũ import biến này.
EMPLOYEE_CSV = "Thông tin Nhân viên - Nhân viên.csv"

# Gemini Keys (Loaded individually from .env)
GEMINI_KEYS = [
    os.getenv("GEMINI_KEY_1"),
    os.getenv("GEMINI_KEY_2"),
    os.getenv("GEMINI_KEY_3"),
    os.getenv("GEMINI_KEY_4"),
]

ADMIN_CHAT_ID = os.getenv("ADMIN_CHAT_ID")
