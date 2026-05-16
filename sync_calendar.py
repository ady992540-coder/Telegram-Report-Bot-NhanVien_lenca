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
        gc = gspread.authorize(creds)
        sheet = gc.open_by_url(SHEET_URL).worksheet(SHEET_NAME)
        service = build('calendar', 'v3', credentials=creds)
        
        # Lấy tất cả giá trị (không dùng get_all_records để tránh lỗi sai tên cột)
        all_values = sheet.get_all_values()
        if len(all_values) < 2:
            print("Sheet không có dữ liệu báo cáo.")
            return
        
        # Lấy dòng cuối cùng có dữ liệu
        last_row = all_values[-1]
        
        # Kiểm tra nếu dòng cuối bị trống hoàn toàn
        if not any(last_row):
            print("Dòng cuối cùng trống, bỏ qua.")
            return

        # Map dữ liệu theo vị trí cột trong ảnh image_4672c2.png
        # Cột A=0(MÃ), B=1(TRẠNG THÁI), C=2(ĐỊA ĐIỂM), E=4(NGÀY), F=5(GIỜ)
        emp_code = last_row[0]
        status   = last_row[1]
        location = last_row[2]
        date_str = last_row[4] # Cột NGÀY
        time_str = last_row[5] # Cột GIỜ

        if not date_str or not time_str:
            print(f"❌ Thiếu dữ liệu thời gian tại dòng cuối: {date_str} {time_str}")
            return

        # Xử lý thời gian
        full_time_str = f"{date_str} {time_str}"
        start_dt = datetime.strptime(full_time_str, "%Y-%m-%d %H:%M:%S")
        end_dt = start_dt + timedelta(minutes=30)

        # Tạo Event
        event = {
            'summary': f'[{emp_code}] {status}',
            'location': location,
            'description': f'Nhân viên: {emp_code} cập nhật trạng thái.',
            'start': {
                'dateTime': start_dt.strftime('%Y-%m-%dT%H:%M:%S'),
                'timeZone': TIMEZONE,
            },
            'end': {
                'dateTime': end_dt.strftime('%Y-%m-%dT%H:%M:%S'),
                'timeZone': TIMEZONE,
            },
            'colorId': '2' 
        }

        service.events().insert(calendarId=CALENDAR_ID, body=event).execute()
        print(f"✅ Đã thêm lịch thành công cho mã {emp_code}")

    except Exception as e:
        print(f"❌ Lỗi thực thi sync_calendar: {e}")

if __name__ == "__main__":
    sync_sheet_to_calendar()