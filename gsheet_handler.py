import gspread
import os
import json
from google.oauth2.service_account import Credentials
from config import SHEET_LINK, TARGET_SHEET
from datetime import datetime

def update_attendance_sheet(emp_code, status, location, username):
    try:
        scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
        
        # Thử đọc credentials từ biến môi trường (cho Render/Cloud)
        creds_json = os.getenv("GOOGLE_CREDENTIALS")
        
        if creds_json:
            # Nếu có biến môi trường, dùng biến đó
            service_account_info = json.loads(creds_json)
            creds = Credentials.from_service_account_info(service_account_info, scopes=scope)
        else:
            # Nếu không, dùng file local (cho máy tính cá nhân)
            if not os.path.exists('credentials.json'):
                raise FileNotFoundError("Không tìm thấy credentials.json và biến GOOGLE_CREDENTIALS")
            creds = Credentials.from_service_account_file('credentials.json', scopes=scope)
            
        client = gspread.authorize(creds)
        
        sheet = client.open_by_url(SHEET_LINK).worksheet(TARGET_SHEET)
        
        now = datetime.now()
        row = [
            emp_code, 
            status, 
            location, 
            f"@{username}", 
            now.strftime("%Y-%m-%d"), 
            now.strftime("%H:%M:%S")
        ]
        sheet.append_row(row)
        return True
    except Exception as e:
        print(f"GSheet Error: {e}")
        return False