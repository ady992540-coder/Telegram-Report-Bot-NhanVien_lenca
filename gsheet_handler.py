import gspread
from google.oauth2.service_account import Credentials
from config import SHEET_LINK, TARGET_SHEET
from datetime import datetime

def update_attendance_sheet(emp_code, status, location, username):
    try:
        scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
        # Bạn cần file credentials.json từ Google Cloud Console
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