"""Tra cứu nhân viên trực tiếp từ tab `Nhân viên` trên Google Sheet.

Thay thế file CSV: dữ liệu luôn là bản mới nhất trên đám mây, không cần
git pull/push khi thêm hoặc sửa nhân viên.

Cột dùng trong tab `Nhân viên`:
    A = mã KTV (ví dụ 074)
    C = username Telegram (ví dụ @aliyah2745)
    D = ID Telegram (số; không đổi khi nhân viên đổi username)
    E = username Telegram dự phòng
    F = link ảnh
"""

import json
import os
import re
import time

from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build

from config import EMPLOYEE_TAB, SHEET_LINK

SCOPES = ["https://www.googleapis.com/auth/spreadsheets.readonly"]
CACHE_TTL = 60  # giây; đủ nhanh mà không gọi API liên tục
SID_RE = re.compile(r"/spreadsheets/d/([A-Za-z0-9_-]+)")

_service = None
_rows = None
_rows_at = 0.0


def _spreadsheet_id():
    if not SHEET_LINK:
        raise RuntimeError("Thiếu biến môi trường SHEET_LINK")
    match = SID_RE.search(SHEET_LINK)
    if not match:
        raise RuntimeError("SHEET_LINK không đúng định dạng Google Sheet")
    return match.group(1)


def _get_service():
    global _service
    if _service is not None:
        return _service

    raw = os.getenv("GOOGLE_CREDENTIALS")
    if raw:
        info = json.loads(raw)
        creds = Credentials.from_service_account_info(info, scopes=SCOPES)
    else:
        creds = Credentials.from_service_account_file(
            "credentials.json", scopes=SCOPES
        )

    _service = build("sheets", "v4", credentials=creds, cache_discovery=False)
    return _service


def _load_rows(force=False, retries=3):
    global _rows, _rows_at
    now = time.monotonic()
    if not force and _rows is not None and (now - _rows_at) < CACHE_TTL:
        return _rows

    last_exc = None
    for attempt in range(retries):
        try:
            result = (
                _get_service()
                .spreadsheets()
                .values()
                .get(spreadsheetId=_spreadsheet_id(),
                     range=f"'{EMPLOYEE_TAB}'!A1:F")
                .execute()
            )
            _rows = result.get("values", [])
            _rows_at = now
            return _rows
        except Exception as exc:
            last_exc = exc
            if attempt < retries - 1:
                time.sleep(1.5 * (attempt + 1))
    raise last_exc


def _norm(value):
    return f"@{str(value or '').strip().replace('@', '')}".lower()


def _norm_id(value):
    """Chỉ giữ chữ số của ID Telegram (bỏ khoảng trắng, chữ 'ID'...)."""
    return "".join(ch for ch in str(value or "").strip() if ch.isdigit())


def _find_by_id(user_id, force=False):
    want = _norm_id(user_id)
    if not want:
        return None

    for row in _load_rows(force=force)[1:]:
        if len(row) < 6:
            row = row + [""] * (6 - len(row))
        if _norm_id(row[3]) == want:
            code = str(row[0]).strip()
            link = str(row[5]).strip() or None
            return code, link
    return None


def _find(username, user_id=None, force=False):
    # Ưu tiên ID Telegram (cột D) vì ID không đổi khi nhân viên đổi username.
    found = _find_by_id(user_id, force=force)
    if found is not None:
        return found

    if not username:
        return None

    want = _norm(username)
    for row in _load_rows(force=force)[1:]:
        if len(row) < 6:
            row = row + [""] * (6 - len(row))
        if _norm(row[2]) == want or _norm(row[4]) == want:
            code = str(row[0]).strip()
            link = str(row[5]).strip() or None
            return code, link
    return None


def clear_cache():
    """Xóa cache để lần gọi sau đọc lại ngay từ Google Sheet."""
    global _rows, _rows_at
    _rows = None
    _rows_at = 0.0


def get_employee_code(username=None, user_id=None):
    """Trả về (mã, link ảnh). Không tìm thấy -> ("Not Found", None).

    Tra theo ID Telegram (cột D) trước, sau đó mới theo username (cột C/E),
    để nhân viên đổi username vẫn cập nhật được.

    Đọc Sheet lỗi sau khi thử lại -> (None, None): bot không được ghi mã giả
    như "Error" vào tab update_attendance.
    """
    if not username and not user_id:
        return "Unknown", None

    try:
        found = _find(username, user_id)
        if found is None:
            # Nhân viên mới có thể vừa được thêm -> đọc lại một lần
            found = _find(username, user_id, force=True)
        return found or ("Not Found", None)
    except Exception as exc:
        print(f"Error reading Google Sheet: {exc}")
        return None, None


def get_employee_link(username=None, user_id=None):
    return get_employee_code(username, user_id)[1]
