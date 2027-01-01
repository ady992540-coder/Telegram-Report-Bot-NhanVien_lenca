import gspread
import os
import json
from google.oauth2.service_account import Credentials
from config import SHEET_LINK, TARGET_SHEET
from datetime import datetime
import pytz

def get_sheet_client():
    scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive","https://www.googleapis.com/auth/calendar"]
    creds_json = os.getenv("GOOGLE_CREDENTIALS")
    if creds_json:
        service_account_info = json.loads(creds_json)
        creds = Credentials.from_service_account_info(service_account_info, scopes=scope)
    else:
        if not os.path.exists('credentials.json'):
            raise FileNotFoundError("Không tìm thấy credentials.json và biến GOOGLE_CREDENTIALS")
        creds = Credentials.from_service_account_file('credentials.json', scopes=scope)
    return gspread.authorize(creds)

def get_now_manila():
    """Lấy thời gian hiện tại theo múi giờ Asia/Manila (UTC+8)"""
    return datetime.now(pytz.timezone('Asia/Manila'))

INVALID_EMPLOYEE_CODES = {"", "error", "unknown", "not found", "none"}

def update_attendance_sheet(emp_code, status, location, username):
    code = str(emp_code or "").strip()
    if code.lower() in INVALID_EMPLOYEE_CODES:
        print(f"⚠️ Bỏ ghi update_attendance: mã không hợp lệ {emp_code!r} (@{username})")
        return False
    try:
        client = get_sheet_client()
        sheet = client.open_by_url(SHEET_LINK).worksheet(TARGET_SHEET)

        now = get_now_manila()
        row = [
            code,
            status, 
            location, 
            f"@{username}", 
            now.strftime("%Y-%m-%d"), 
            now.strftime("%H:%M:%S")
        ]
        sheet.append_row(row)
        return True
    except Exception as e:
        print(f"GSheet Error (Attendance): {e}")
        return False

CHAT_ID_SHEET = "chat_id_nhan_vien"


def save_chat_id(username, chat_id, ten=""):
    """Lưu/cập nhật cặp username <-> chat_id (ID số Telegram) vào tab chat_id_nhan_vien."""
    try:
        client = get_sheet_client()
        workbook = client.open_by_url(SHEET_LINK)
        try:
            sheet = workbook.worksheet(CHAT_ID_SHEET)
        except gspread.exceptions.WorksheetNotFound:
            sheet = workbook.add_worksheet(title=CHAT_ID_SHEET, rows="1000", cols="4")
            sheet.append_row(["USERNAME", "CHAT_ID", "TEN", "CAP_NHAT"])

        uname_raw = str(username or "").strip().lstrip("@")
        uname = f"@{uname_raw}" if uname_raw else ""
        cid = str(chat_id or "").strip()
        if not cid:
            return False
        now = get_now_manila().strftime("%Y-%m-%d %H:%M:%S")

        data = sheet.get_all_values()
        for i, row in enumerate(data[1:], start=2):
            row = row + [""] * (4 - len(row))
            cung_cid = str(row[1]).strip() == cid
            cung_uname = bool(uname) and str(row[0]).strip().lower() == uname.lower()
            if cung_cid or cung_uname:
                sheet.update(f"A{i}:D{i}", [[uname or str(row[0]).strip(), cid, ten or str(row[2]).strip(), now]])
                return True
        sheet.append_row([uname, cid, ten or "", now])
        return True
    except Exception as e:
        print(f"GSheet Error (Chat ID): {e}")
        return False


def save_active_reports_bulk(emp_code, reports_data):
    """Lưu hàng loạt ID tin nhắn vào Sheet trong 1 lần mở duy nhất"""
    try:
        if not reports_data: return True
        
        client = get_sheet_client()
        workbook = client.open_by_url(SHEET_LINK)
        
        try:
            sheet = workbook.worksheet("active_reports")
        except gspread.exceptions.WorksheetNotFound:
            sheet = workbook.add_worksheet(title="active_reports", rows="100", cols="3")
            sheet.append_row(["emp_code", "channel_id", "message_id"])

        rows_to_add = []
        for r in reports_data:
            rows_to_add.append([str(emp_code), str(r['channel_id']), str(r['message_id'])])
        
        sheet.append_rows(rows_to_add)
        return True
    except Exception as e:
        print(f"GSheet Error (Bulk Save): {e}")
        return False

def save_active_report(emp_code, channel_id, message_id):
    """(Cũ - nên dùng bulk) Lưu ID tin nhắn đơn lẻ"""
    return save_active_reports_bulk(emp_code, [{"channel_id": channel_id, "message_id": message_id}])

def get_and_clear_active_reports(emp_code):
    """Lấy danh sách message_id cũ của nhân viên và xóa khỏi Sheet"""
    reports = []
    try:
        client = get_sheet_client()
        workbook = client.open_by_url(SHEET_LINK)
        
        try:
            sheet = workbook.worksheet("active_reports")
        except gspread.exceptions.WorksheetNotFound:
            return []

        data = sheet.get_all_values()
        if len(data) <= 1: return [] # Chỉ có header

        new_rows = [data[0]] # Giữ header
        emp_code_str = str(emp_code)

        for i in range(1, len(data)):
            if data[i][0] == emp_code_str:
                reports.append({
                    "channel_id": data[i][1],
                    "message_id": int(data[i][2])
                })
            else:
                new_rows.append(data[i])
        
        # Cập nhật lại sheet (xóa các hàng đã lấy)
        if len(reports) > 0:
            sheet.update('A1', new_rows)
            # Xóa các dòng thừa phía dưới sau khi update
            total_rows = len(data)
            new_total = len(new_rows)
            if total_rows > new_total:
                # Lưu ý: gspread update không xóa dòng cũ nếu dữ liệu mới ngắn hơn
                # Nhưng ở đây ta dùng update A1 với mảng mới, ta cần clear phần còn lại
                pass 
            # Cách an toàn hơn: clear toàn bộ và ghi lại
            sheet.clear()
            sheet.update('A1', new_rows)

        return reports
    except Exception as e:
        print(f"GSheet Error (Clear): {e}")
        return []
