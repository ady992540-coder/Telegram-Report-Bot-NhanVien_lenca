import os

import httpx
from dotenv import load_dotenv

from employee_db import get_employee_code

# Load cấu hình
load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")
CHANNELS = ["@kenhThuNghiem01", "@kenhThuNghiem02", "@kenhThuNghiem03"]


def SEND_AVAILABLE_REPORT(USERNAME):
    try:
        emp_code, emp_link = get_employee_code(USERNAME)

        if not emp_link:
            print(f"❌ Không tìm thấy link cho {USERNAME} (mã: {emp_code})")
            return

        for channel in CHANNELS:
            url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
            params = {"chat_id": channel, "text": emp_link}
            httpx.get(url, params=params)

        print(f"✅ Đã gửi link cho {USERNAME} (mã {emp_code})")

    except Exception as exc:
        print(f"Error: {exc}")
