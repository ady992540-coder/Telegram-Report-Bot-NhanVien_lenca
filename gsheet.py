import gspread
from google.oauth2.service_account import Credentials

def update_to_sheet(data):
    # Kết nối đến Google Sheet bằng Service Account
    scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
    creds = Credentials.from_service_account_file('credentials.json', scopes=scope)
    client = gspread.authorize(creds)
    
    sheet = client.open_by_url(SHEET_LINK).worksheet(TARGET_SHEET)
    sheet.append_row(data)