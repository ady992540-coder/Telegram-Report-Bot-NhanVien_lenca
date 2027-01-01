"""Chặn người lạ dùng bot @update_available_everyhour_bot.

Quy tắc: username/ID Telegram không có trong tab `Nhân viên` của Google Sheet
master thì bot trả lời bằng tiếng Anh, mời liên hệ CSKH để phỏng vấn trước
khi nhận việc.

Ngoài ra có danh sách ĐÃ ĐUỔI VIỆC (DA_DUOI_VIEC): chặn tuyệt đối trước khi
tra Google Sheet, nên dù dòng nhân viên còn nằm trên Sheet thì bot vẫn không
cho cập nhật trạng thái.

Dùng trong main.py:
    from employee_guard import kiem_tra_nhan_vien, cau_chan_nguoi_la
"""

from employee_db import get_employee_code

# Danh sách nhân viên đã bị đuổi việc — chặn tuyệt đối, không đọc Google Sheet.
# Khớp theo ID Telegram (không đổi khi đổi username) và cả theo username.
DA_DUOI_VIEC = {
    "ids": {
        # 446 @xscarchan — pasay-recommend, đuổi việc 01/01/2027
        "8344881332": "446 @xscarchan",
    },
    "usernames": {
        "@xscarchan": "446 @xscarchan",
    },
}

# Câu tiếng Anh trả cho nhân viên đã bị đuổi việc.
FIRED_MESSAGE = (
    "You have been fired. You are no longer an employee of our company.\n\n"
    "You are NOT allowed to update your status on "
    "@update_available_everyhour_bot anymore.\n"
    "Any update you send will be rejected.\n\n"
    "Please do not use this bot again. Thank you."
)

# Câu tiếng Anh bắt buộc trả cho người chưa có trong danh sách nhân viên.
NOT_EMPLOYEE_MESSAGE = (
    "You are not yet an employee of our company.\n"
    "Please contact https://t.me/xiuche_gaigoi2025 "
    "for an interview before starting work."
)

# Lỗi tạm thời khi không đọc được Google Sheet: vẫn chặn nhưng báo khác
# để nhân viên thật không bị hiểu nhầm là người ngoài công ty.
SHEET_ERROR_MESSAGE = (
    "We cannot verify your account right now. "
    "Please try again later or contact https://t.me/xiuche_gaigoi2025."
)

MA_KHONG_TIM_THAY = {"Not Found", "Unknown"}

TRANG_THAI_NHAN_VIEN = "nhan_vien"
TRANG_THAI_KHONG_PHAI = "khong_phai"
TRANG_THAI_LOI_SHEET = "loi_doc_sheet"
TRANG_THAI_DA_DUOI_VIEC = "da_duoi_viec"


def _norm_id(value):
    return "".join(ch for ch in str(value or "").strip() if ch.isdigit())


def _norm_username(value):
    return "@" + str(value or "").strip().replace("@", "").lower()


def nhan_vien_da_duoi_viec(username=None, user_id=None):
    """Trả về nhãn nhân viên đã bị đuổi việc, hoặc None nếu không có trong sổ."""
    nhan = DA_DUOI_VIEC["ids"].get(_norm_id(user_id))
    if nhan:
        return nhan
    return DA_DUOI_VIEC["usernames"].get(_norm_username(username))


def kiem_tra_nhan_vien(username=None, user_id=None):
    """Trả về (mã, link, trạng thái).

    - Đã bị đuổi việc: ("Fired", None, "da_duoi_viec") — chặn trước Sheet
    - Có trong Sheet: (mã, link, "nhan_vien")
    - Không có trong Sheet: (mã gốc, None, "khong_phai")
    - Đọc Sheet lỗi: (None, None, "loi_doc_sheet")
    """
    nhan = nhan_vien_da_duoi_viec(username, user_id)
    if nhan:
        print(f"⛔ Chặn người đã bị đuổi việc {nhan} "
              f"(@{str(username or '').replace('@', '')}, ID {user_id}) dùng bot")
        return "Fired", None, TRANG_THAI_DA_DUOI_VIEC

    code, link = get_employee_code(username, user_id)
    if code in MA_KHONG_TIM_THAY:
        return code, link, TRANG_THAI_KHONG_PHAI
    if code is None:
        return None, None, TRANG_THAI_LOI_SHEET
    return code, link, TRANG_THAI_NHAN_VIEN


def cau_chan_nguoi_la(trang_thai):
    """Câu trả lời khi không phải nhân viên (hoặc không đọc được Sheet)."""
    if trang_thai == TRANG_THAI_DA_DUOI_VIEC:
        return FIRED_MESSAGE
    if trang_thai == TRANG_THAI_LOI_SHEET:
        return SHEET_ERROR_MESSAGE
    return NOT_EMPLOYEE_MESSAGE
