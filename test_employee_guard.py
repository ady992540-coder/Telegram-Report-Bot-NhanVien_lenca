"""Tự kiểm tra logic chặn người lạ dùng bot @update_available_everyhour_bot.

Không cần mạng, không gọi Telegram thật, không ghi Google Sheet thật.
Cách chạy:
    python bot_update_available_patch/test_employee_guard.py
"""

import asyncio
import sys
import types
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))

# Giả lập config để không cần biến môi trường
cfg = types.ModuleType("config")
cfg.BOT_TOKEN = "123:test"
cfg.CHANNELS = []
cfg.ADMIN_CHAT_ID = None
cfg.SHEET_LINK = "https://docs.google.com/spreadsheets/d/test/edit"
cfg.EMPLOYEE_TAB = "Nhân viên"
sys.modules["config"] = cfg

# Giả lập employee_db: trả kết quả theo bảng cố định
emp_db = types.ModuleType("employee_db")
THEO_ID = {
    111: ("074", "https://t.me/xiuche_gaigoi_manila_06/1178"),
    222: ("075", "https://t.me/xiuche_gaigoi_manila_06/1179"),
    333: ("Not Found", None),
    444: ("Not Found", None),
    555: (None, None),
    # 446 vẫn còn trên tab «Nhân viên» — nhưng đã bị đuổi việc, phải bị chặn
    8344881332: ("450", "https://t.me/xscarchan/484286"),
}


def _get_employee_code(username=None, user_id=None):
    # Giống employee_db thật: ưu tiên ID Telegram, ID không đổi khi đổi username
    if user_id in THEO_ID:
        return THEO_ID[user_id]
    if username == "nhanvien01":
        return ("074", "https://t.me/xiuche_gaigoi_manila_06/1178")
    if username == "xscarchan":
        return ("450", "https://t.me/xscarchan/484286")
    return ("Not Found", None)


emp_db.get_employee_code = _get_employee_code
sys.modules["employee_db"] = emp_db

from employee_guard import (  # noqa: E402
    kiem_tra_nhan_vien, cau_chan_nguoi_la, NOT_EMPLOYEE_MESSAGE,
    SHEET_ERROR_MESSAGE, FIRED_MESSAGE, TRANG_THAI_NHAN_VIEN,
    TRANG_THAI_KHONG_PHAI, TRANG_THAI_LOI_SHEET,
    TRANG_THAI_DA_DUOI_VIEC,
)


class TinNhan:
    def __init__(self):
        self.da_gui = []
        self.da_xoa = 0

    async def reply_text(self, text, **kw):
        self.da_gui.append(text)
        return self

    async def delete(self):
        self.da_xoa += 1

    async def edit_message_text(self, text=None, **kw):
        self.da_gui.append(text)


class NguoiDung:
    def __init__(self, username, uid, first_name="Test"):
        self.username = username
        self.id = uid
        self.first_name = first_name
        self.last_name = ""


class CapNhat:
    def __init__(self, username, uid, data=None, callback=False):
        self.effective_user = NguoiDung(username, uid)
        self.message = TinNhan()
        self.callback_query = None
        if callback:
            class Query:
                def __init__(self, user, du_lieu):
                    self.from_user = user
                    self.data = du_lieu
                    self.edited = []

                async def answer(self):
                    pass

                async def edit_message_text(self, text=None, **kw):
                    self.edited.append(text)

            self.callback_query = Query(self.effective_user, data)


class Context:
    def __init__(self):
        self.user_data = {}
        self.job_queue = None

        class Bot:
            sent = []

            async def send_message(self, chat_id=None, text=None, **kw):
                Bot.sent.append((chat_id, text))

            async def delete_message(self, **kw):
                return True

            async def copy_message(self, **kw):
                class M:
                    message_id = 1
                return M()

            async def send_message2(self, **kw):
                return True

        self.bot = Bot()


def kiem_tra_guard():
    assert kiem_tra_nhan_vien("nhanvien01", 111)[2] == TRANG_THAI_NHAN_VIEN
    # Nhân viên đổi username nhưng đúng ID vẫn nhận được
    assert kiem_tra_nhan_vien("ten_moi", 222)[2] == TRANG_THAI_NHAN_VIEN
    assert kiem_tra_nhan_vien("la01", 333)[2] == TRANG_THAI_KHONG_PHAI
    assert kiem_tra_nhan_vien(None, 444)[2] == TRANG_THAI_KHONG_PHAI
    assert kiem_tra_nhan_vien("loi_sheet", 555)[2] == TRANG_THAI_LOI_SHEET
    assert cau_chan_nguoi_la(TRANG_THAI_KHONG_PHAI) == NOT_EMPLOYEE_MESSAGE
    assert cau_chan_nguoi_la(TRANG_THAI_LOI_SHEET) == SHEET_ERROR_MESSAGE
    assert "xiuche_gaigoi2025" in NOT_EMPLOYEE_MESSAGE
    assert NOT_EMPLOYEE_MESSAGE.startswith("You are not yet an employee")
    # 446 @xscarchan đã bị đuổi việc: chặn trước khi tra Sheet
    assert kiem_tra_nhan_vien("xscarchan", 8344881332)[2] == TRANG_THAI_DA_DUOI_VIEC
    # Đổi username nhưng đúng ID vẫn bị chặn
    assert kiem_tra_nhan_vien("ten_moi_446", 8344881332)[2] == TRANG_THAI_DA_DUOI_VIEC
    # Đúng username nhưng ID khác vẫn bị chặn
    assert kiem_tra_nhan_vien("@xscarchan", 123456789)[2] == TRANG_THAI_DA_DUOI_VIEC
    assert cau_chan_nguoi_la(TRANG_THAI_DA_DUOI_VIEC) == FIRED_MESSAGE
    assert FIRED_MESSAGE.startswith("You have been fired")
    assert "@update_available_everyhour_bot" in FIRED_MESSAGE


async def kiem_tra_handler():
    # Giả lập gsheet_handler để main.py import được mà không đụng Sheet thật
    gs = types.ModuleType("gsheet_handler")
    gs.da_ghi_bang = []

    def update_attendance_sheet(*a, **k):
        gs.da_ghi_bang.append(a)
        return True

    gs.update_attendance_sheet = update_attendance_sheet
    gs.save_active_report = lambda *a, **k: True
    gs.get_and_clear_active_reports = lambda *a, **k: []
    gs.save_active_reports_bulk = lambda *a, **k: True
    gs.get_now_manila = lambda: __import__("datetime").datetime(2026, 12, 29, 22, 0)
    gs.da_luu = []

    def save_chat_id(u, i, ten=""):
        gs.da_luu.append((u, i, ten))
        return True

    gs.save_chat_id = save_chat_id
    sys.modules["gsheet_handler"] = gs

    import main as bot_main  # noqa: E402

    # 1. Người lạ bấm /start -> chỉ nhận câu tiếng Anh, không lưu chat_id
    for ten, uid in [("la01", 333), (None, 444)]:
        gs.da_luu.clear()
        u = CapNhat(ten, uid)
        kq = await bot_main.START(u, Context())
        assert kq == bot_main.ConversationHandler.END
        assert u.message.da_gui == [NOT_EMPLOYEE_MESSAGE]
        assert gs.da_luu == []

    # 2. Nhân viên bấm /start -> được lưu chat_id, không bị chặn
    gs.da_luu.clear()
    u = CapNhat("nhanvien01", 111)
    kq = await bot_main.START(u, Context())
    assert kq == bot_main.CHOOSING_STATUS_
    assert gs.da_luu == [("nhanvien01", 111, "Test")]
    assert len(u.message.da_gui) == 2
    assert NOT_EMPLOYEE_MESSAGE not in u.message.da_gui

    # 3. Người lạ gửi tin nhắn thường -> nhận câu tiếng Anh
    u = CapNhat("la01", 333)
    await bot_main.tra_loi_nguoi_la(u, Context())
    assert u.message.da_gui == [NOT_EMPLOYEE_MESSAGE]

    # 4. Nhân viên gửi tin nhắn thường -> không bị dội câu chặn
    u = CapNhat("nhanvien01", 111)
    await bot_main.tra_loi_nguoi_la(u, Context())
    assert u.message.da_gui == []

    # 5. Người lạ bấm chọn trạng thái -> bị chặn ngay, không hiện bảng địa điểm
    u = CapNhat("la01", 333, data="Available", callback=True)
    kq = await bot_main.STATUS_CALLBACK(u, Context())
    assert kq == bot_main.ConversationHandler.END
    assert u.callback_query.edited == [NOT_EMPLOYEE_MESSAGE]

    # 6. Người lạ bấm chọn địa điểm -> bị chặn, không ghi Sheet
    u = CapNhat("la01", 333, data="Pasay", callback=True)
    kq = await bot_main.location_callback(u, Context())
    assert kq == bot_main.ConversationHandler.END
    assert u.callback_query.edited == [NOT_EMPLOYEE_MESSAGE]

    # 7. Nhân viên bấm chọn trạng thái -> đi tiếp bình thường
    u = CapNhat("nhanvien01", 111, data="Available", callback=True)
    kq = await bot_main.STATUS_CALLBACK(u, Context())
    assert kq == bot_main.CHOOSING_LOCATION_
    assert NOT_EMPLOYEE_MESSAGE not in u.callback_query.edited

    # 8. Đọc Sheet lỗi -> báo không xác minh được, không mời phỏng vấn
    u = CapNhat("loi_sheet", 555)
    kq = await bot_main.START(u, Context())
    assert kq == bot_main.ConversationHandler.END
    assert u.message.da_gui == [SHEET_ERROR_MESSAGE]

    # 9. 446 @xscarchan đã bị đuổi việc -> nhận câu tiếng Anh, không lưu chat_id
    gs.da_luu.clear()
    gs.da_ghi_bang.clear()
    u = CapNhat("xscarchan", 8344881332)
    kq = await bot_main.START(u, Context())
    assert kq == bot_main.ConversationHandler.END
    assert u.message.da_gui == [FIRED_MESSAGE]
    assert gs.da_luu == []

    # 10. 446 bấm chọn trạng thái -> bị chặn, không hiện bảng địa điểm
    u = CapNhat("xscarchan", 8344881332, data="Available", callback=True)
    kq = await bot_main.STATUS_CALLBACK(u, Context())
    assert kq == bot_main.ConversationHandler.END
    assert u.callback_query.edited == [FIRED_MESSAGE]

    # 11. 446 bấm chọn địa điểm -> bị chặn, không ghi gì vào tab update_attendance
    u = CapNhat("xscarchan", 8344881332, data="Pasay", callback=True)
    kq = await bot_main.location_callback(u, Context())
    assert kq == bot_main.ConversationHandler.END
    assert u.callback_query.edited == [FIRED_MESSAGE]
    assert gs.da_ghi_bang == []


def test_dem():
    return 11


def main():
    kiem_tra_guard()
    asyncio.run(kiem_tra_handler())
    print("🟢 Tất cả kiểm tra đạt (11/11)")


if __name__ == "__main__":
    main()
