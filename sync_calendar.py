import os
import json
import gspread
from datetime import datetime, timedelta
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build

# --- CẤU HÌNH ---
SHEET_URL = "https://docs.google.com/spreadsheets/d/103uW3heFVkI04ZztceLELQHSRqXJZhX85mkPg6oiIyA/edit#gid=1448034609"
SHEET_NAME = "update_attendance"
CALENDAR_ID = "xxinh3041@gmail.com" 
TIMEZONE = 'Asia/Manila'

def get_creds():
    scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive", "https://www.googleapis.com/auth/calendar"]
    creds_json = os.getenv("GOOGLE_CREDENTIALS")
    if creds_json:
        return Credentials.from_service_account_info(json.loads(creds_json), scopes=scope)
    return Credentials.from_service_account_file('credentials.json', scopes=scope)

def sync_sheet_to_calendar():
    try:
        creds = get_creds()
        gc = gspread.authorize(creds)
        sheet = gc.open_by_url(SHEET_URL).worksheet(SHEET_NAME)
        service = build('calendar', 'v3', credentials=creds)
        
        # Lấy toàn bộ dữ liệu dưới dạng danh sách (list)
        all_rows = sheet.get_all_values()
        if len(all_rows) < 2: return

        # Tìm dòng cuối cùng có chứa dữ liệu (tránh dòng trống)
        last_row = None
        for row in reversed(all_rows):
            if any(row) and len(row) >= 6: # Đảm bảo dòng có ít nhất 6 cột
                last_row = row
                break
        
        if not last_row:
            print("Không tìm thấy dòng dữ liệu hợp lệ.")
            return

        # Đọc theo vị trí cột (index bắt đầu từ 0)
        emp_code = last_row[0] # Cột A
        status   = last_row[1] # Cột B
        location = last_row[2] # Cột C
        date_val = last_row[4] # Cột E (NGÀY)
        time_val = last_row[5] # Cột F (GIỜ)

        if not date_val.strip() or not time_val.strip():
            print("❌ Ô thời gian bị trống.")
            return

        # Chuyển đổi thời gian
        full_time_str = f"{date_val.strip()} {time_val.strip()}"
        start_dt = datetime.strptime(full_time_str, "%Y-%m-%d %H:%M:%S")
        end_dt = start_dt + timedelta(minutes=30)

        # Tạo sự kiện
        event = {
            'summary': f'[{emp_code}] {status}',
            'location': location,
            'description': f'Nhân viên {emp_code} cập nhật tại {location}',
            'start': {'dateTime': start_dt.strftime('%Y-%m-%dT%H:%M:%S'), 'timeZone': TIMEZONE},
            'end': {'dateTime': end_dt.strftime('%Y-%m-%dT%H:%M:%S'), 'timeZone': TIMEZONE},
            'colorId': '2'
        }

        service.events().insert(calendarId=CALENDAR_ID, body=event).execute()
        print(f"✅ Đã thêm Calendar cho nhân viên {emp_code}")

    except Exception as e:
        print(f"❌ Lỗi: {str(e)}")

if __name__ == "__main__":
    sync_sheet_to_calendar()