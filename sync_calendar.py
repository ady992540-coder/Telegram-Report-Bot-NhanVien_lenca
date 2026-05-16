import os
import json
import gspread
from datetime import datetime, timedelta
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
import pytz

# --- CẤU HÌNH ---
SHEET_URL = "https://docs.google.com/spreadsheets/d/103uW3heFVkI04ZztceLELQHSRqXJZhX85mkPg6oiIyA/edit#gid=1448034609"
SHEET_NAME = "update_attendance"
CALENDAR_ID = "xxinh3041@gmail.com" # ID lịch của bạn
TIMEZONE = 'Asia/Manila'

def get_creds():
    # Tận dụng biến môi trường trên Render hoặc file local
    scope = [
        "https://spreadsheets.google.com/feeds",
        "https://www.googleapis.com/auth/drive",
        "https://www.googleapis.com/auth/calendar"
    ]
    creds_json = os.getenv("GOOGLE_CREDENTIALS")
    if creds_json:
        return Credentials.from_service_account_info(json.loads(creds_json), scopes=scope)
    return Credentials.from_service_account_file('credentials.json', scopes=scope)

def sync_sheet_to_calendar():
    try:
        creds = get_creds()
        # Kết nối GSheet
        gc = gspread.authorize(creds)
        sheet = gc.open_by_url(SHEET_URL).worksheet(SHEET_NAME)
        
        # Kết nối Calendar
        service = build('calendar', 'v3', credentials=creds)
        
        # Lấy dữ liệu từ Sheet (Lấy dòng cuối cùng vừa mới cập nhật)
        records = sheet.get_all_records()
        if not records:
            print("Sheet trống.")
            return
        
        last_row = records[-1] # Lấy dữ liệu mới nhất
        
        emp_code = last_row.get('emp_code', 'N/A')
        status = last_row.get('status', 'N/A')
        location = last_row.get('location', 'N/A')
        date_str = last_row.get('date', '') # Giả định định dạng YYYY-MM-DD
        time_str = last_row.get('time', '') # Giả định định dạng HH:MM:SS

        # Xử lý thời gian
        start_dt = datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M:%S")
        end_dt = start_dt + timedelta(minutes=30)

        # Tạo Event
        event = {
            'summary': f'[{emp_code}] {status}',
            'location': location,
            'description': f'Cập nhật tự động từ Sheet. Nhân viên: {emp_code}',
            'start': {
                'dateTime': start_dt.strftime('%Y-%m-%dT%H:%M:%S'),
                'timeZone': TIMEZONE,
            },
            'end': {
                'dateTime': end_dt.strftime('%Y-%m-%dT%H:%M:%S'),
                'timeZone': TIMEZONE,
            },
            'colorId': '2' # Màu xanh lá
        }

        service.events().insert(calendarId=CALENDAR_ID, body=event).execute()
        print(f"✅ Đã thêm lịch cho {emp_code}: {status} tại {location}")

    except Exception as e:
        print(f"❌ Lỗi: {e}")

if __name__ == "__main__":
    sync_sheet_to_calendar()