import sys
import logging
import os
import threading
from flask import Flask
from datetime import datetime, time, timedelta
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler, 
    ContextTypes, ConversationHandler
)
from config import BOT_TOKEN, CHANNELS, ADMIN_CHAT_ID
from employee_db import get_employee_code
from employee_guard import (
    kiem_tra_nhan_vien, cau_chan_nguoi_la, TRANG_THAI_NHAN_VIEN,
)
from gsheet_handler import update_attendance_sheet, save_active_report, get_and_clear_active_reports, save_active_reports_bulk, get_now_manila, save_chat_id
import traceback
import html
import json

from telegram import Update, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import MessageHandler, filters

# Thêm LinkPreviewOptions vào đoạn import của telegram
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, LinkPreviewOptions

# Setup Flask for Render Health Check
SERVER = Flask(__name__)

@SERVER.route('/')
def HOME():
    return "Bot is running!"

def RUN_FLASK():
    # Render cung cấp cổng qua biến môi trường PORT
    PORT = int(os.environ.get("PORT", 8080))
    SERVER.run(host='0.0.0.0', port=PORT)

# Thiết lập Log
logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)

# Trạng thái hội thoại
CHOOSING_STATUS_, CHOOSING_LOCATION_ = range(2)


async def gui_cau_chan(query, context, trang_thai):
    """Trả câu tiếng Anh cho người không có trong tab Nhân viên hoặc đã bị đuổi việc."""
    cau = cau_chan_nguoi_la(trang_thai)
    try:
        await query.edit_message_text(text=cau)
    except Exception:
        await context.bot.send_message(chat_id=query.from_user.id, text=cau)


async def tra_loi_nguoi_la(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Người lạ nhắn bất kì nội dung gì (không phải /start) cũng bị nhắc."""
    _u = update.effective_user
    if not _u:
        return
    _, _, trang_thai = kiem_tra_nhan_vien(
        getattr(_u, "username", None), getattr(_u, "id", None))
    if trang_thai == TRANG_THAI_NHAN_VIEN:
        return
    print(f"⛔ Chặn người lạ @{getattr(_u, 'username', None)} "
          f"(ID {getattr(_u, 'id', None)}) dùng bot")
    if update.message:
        await update.message.reply_text(cau_chan_nguoi_la(trang_thai))


async def START(update: Update, context: ContextTypes.DEFAULT_TYPE):
    _u = update.effective_user
    username = getattr(_u, "username", None)
    user_id = getattr(_u, "id", None)
    _, _, trang_thai = kiem_tra_nhan_vien(username, user_id)
    if trang_thai != TRANG_THAI_NHAN_VIEN:
        print(f"⛔ Chặn người lạ @{username} (ID {user_id}) dùng bot")
        await update.message.reply_text(cau_chan_nguoi_la(trang_thai))
        return ConversationHandler.END

    # Lưu chat_id (ID số) mỗi khi nhân viên nhấn /start
    try:
        _ten = " ".join(x for x in [getattr(_u, "first_name", ""), getattr(_u, "last_name", "")] if x)
        save_chat_id(username, user_id, _ten)
    except Exception as e:
        print(f"Không lưu được chat_id: {e}")

    # Bàn phím dưới cùng có nút /start luôn hiện để nhân viên bấm bất kì lúc nào
    try:
        await update.message.reply_text(
            "Tap the /start button below anytime to update your status.",
            reply_markup=ReplyKeyboardMarkup([["/start"]], resize_keyboard=True, is_persistent=True),
        )
    except Exception as e:
        print(f"Không gửi được nút /start: {e}")


    KEYBOARD = [
        [InlineKeyboardButton("🟢 AVAILABLE (READY) 🟢", callback_data='Available')],
        [InlineKeyboardButton("🔴 NOT AVAILABLE 🔴", callback_data='Not Available')],
        [InlineKeyboardButton("🌙 OFF DUTY (SLEEP) 🌙", callback_data='Off duty')],
        [InlineKeyboardButton("⏳ REST 1 HOUR ⏳", callback_data='Rest 1 hour')],
        [InlineKeyboardButton("⌛ REST 3 HOUR ⌛", callback_data='Rest 3 hour')],
        [InlineKeyboardButton("🏥 MENSTRUATION 🏥", callback_data='Menstruation')],
    ]

    REPLY_MARKUP = InlineKeyboardMarkup(KEYBOARD)
    await update.message.reply_text("✨ **WHAT IS YOUR STATUS NOW?** ✨", reply_markup=REPLY_MARKUP,parse_mode='Markdown')
    return CHOOSING_STATUS_

async def STATUS_CALLBACK(update: Update, context: ContextTypes.DEFAULT_TYPE):
    QUERY = update.callback_query
    await QUERY.answer()
    _u = QUERY.from_user
    _, _, trang_thai = kiem_tra_nhan_vien(
        getattr(_u, "username", None), getattr(_u, "id", None))
    if trang_thai != TRANG_THAI_NHAN_VIEN:
        print(f"⛔ Chặn người lạ @{getattr(_u, 'username', None)} "
              f"(ID {getattr(_u, 'id', None)}) dùng bot")
        await gui_cau_chan(QUERY, context, trang_thai)
        return ConversationHandler.END
    context.user_data['status'] = QUERY.data
    
    # Layout 12 địa điểm chia làm 4 dòng như yêu cầu
    LOCATION_KEYBOARD  = [
        [InlineKeyboardButton("📍Alabang", callback_data="Alabang"), 
         InlineKeyboardButton("📍Cavite", callback_data="Cavite"), 
         InlineKeyboardButton("📍Makati", callback_data="Makati")],
        [InlineKeyboardButton("📍Malate", callback_data="Malate"), 
         InlineKeyboardButton("📍Manila", callback_data="Manila"), 
         InlineKeyboardButton("📍Parañaque", callback_data="Parañaque")],
        [InlineKeyboardButton("📍Pasay", callback_data="Pasay"), 
         InlineKeyboardButton("📍Taguig", callback_data="Taguig"), 
         InlineKeyboardButton("📍Quezon City", callback_data="Quezon City")],
        [InlineKeyboardButton("📍Pasig", callback_data="Pasig"), 
         InlineKeyboardButton("📍Angeles City", callback_data="Angeles City"), 
         InlineKeyboardButton("📍Clark", callback_data="Clark")]
    ]
    REPLY_MARKUP = InlineKeyboardMarkup(LOCATION_KEYBOARD )
 
    await QUERY.edit_message_text(
       
        text=f"✅ Status: {QUERY.data}\n\n✨ **WHERE IS YOUR LOCATION NOW?** ✨",
        reply_markup=REPLY_MARKUP,
        parse_mode='Markdown'
        )
    
    # --- THIẾT LẬP NHẮC NHỞ CHỌN ĐỊA ĐIỂM (5 PHÚT) ---
    if context.job_queue:
        user_id = QUERY.from_user.id
        job_name = f"loc_remind_{user_id}"
        
        # Hủy job cũ nếu có (tránh trùng lặp)
        current_jobs = context.job_queue.get_jobs_by_name(job_name)
        for job in current_jobs:
            job.schedule_removal()
            
        # Đặt job mới
        context.job_queue.run_once(
            send_location_reminder, 
            timedelta(minutes=1), 
            chat_id=user_id, 
            name=job_name
        )
    # -----------------------------------------------

    return CHOOSING_LOCATION_

async def location_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    
    query = update.callback_query # Lấy tín hiệu từ nút bấm Inline

    await query.answer()

    _u = query.from_user
    username = _u.username
    user_id = _u.id
    emp_code, emp_link, trang_thai = kiem_tra_nhan_vien(username, user_id)
    if trang_thai != TRANG_THAI_NHAN_VIEN:
        print(f"⛔ Chặn người lạ @{username} (ID {user_id}) dùng bot")
        await gui_cau_chan(query, context, trang_thai)
        return ConversationHandler.END

    # --- HỦY NHẮC NHỞ CHỌN ĐỊA ĐIỂM VÌ ĐÃ CHỌN XONG ---
    if context.job_queue:
        user_id = query.from_user.id
        job_name = f"loc_remind_{user_id}"
        current_jobs = context.job_queue.get_jobs_by_name(job_name)
        for job in current_jobs:
            job.schedule_removal()
    # -----------------------------------------------

    location = query.data
    status = context.user_data.get('status')

    # Lưu lại chat_id mỗi khi nhân viên gửi trạng thái (để gửi tin/ảnh/video sau này)
    try:
        _ten = " ".join(x for x in [getattr(_u, "first_name", ""), getattr(_u, "last_name", "")] if x)
        save_chat_id(username, user_id, _ten)
    except Exception as e:
        print(f"Không lưu được chat_id: {e}")

    
    # 1. Tìm mã nhân viên (ưu tiên ID Telegram ở cột D, không đổi khi đổi username)
  

    # mã nhân viên và link ảnh đã lấy từ employee_guard.kiem_tra_nhan_vien

    if not emp_code or str(emp_code).strip() in ("Error", "Unknown"):
        await query.edit_message_text(
            "⚠️ <b>Không tra được mã nhân viên lúc này.</b>\n"
            "Vui lòng thử lại sau 1–2 phút.",
            parse_mode='HTML',
        )
        return

    # 2. Lưu vào Google Sheet
    success_gsheet = update_attendance_sheet(emp_code, status, location, username or str(user_id))
    if success_gsheet:
        print(f"✅ Đã ghi vào GSheet cho nhân viên {emp_code}")
    
    # 2. Phản hồi cho nhân viên (Bot Interface)
    now = get_now_manila()
    confirm_msg = (
        f"✅ <b>Update Success!</b>\n\n"
        f"🆔 Code number: {emp_code}\n"
        f"📊 Status: {status}\n"
        f"📍 Location: {location}\n"
        f"🕒 Date: {now.strftime('%Y-%m-%d')} Time: {now.strftime('%H:%M:%S')}"
    )
    await query.edit_message_text(confirm_msg, parse_mode='HTML')
    




    # --- Logic XÓA TIN NHẮN CŨ (ĐÃ NÂNG CẤP) ---
    old_reports = get_and_clear_active_reports(emp_code)
    for r in old_reports:
        try:
            # Chỉ cố gắng xóa nếu có đủ thông tin
            if r.get("channel_id") and r.get("message_id"):
                await context.bot.delete_message(chat_id=r["channel_id"], message_id=r["message_id"])
        except Exception:
            # Hoàn toàn im lặng nếu lỗi để Bot tập trung gửi tin nhắn mới
            # Không in lỗi ra log nữa để tránh làm rối Henry
            continue




    # --- BẢNG TRA CỨU ĐA NGÔN NGỮ ---
    STATUS_MAP = {
        "Available": "Available | Sẵn sàng | 有空 | 가능",
        "Not Available": "Busy | Bận | 忙碌 | 바쁨",
        "Off duty": "Off Duty | Tan ca | 下班 | 퇴근",
        "Rest 1 hour": "Rest 1h | Nghỉ 1h | 休息1h | 1h 휴식",
        "Rest 3 hour": "Rest 3h | Nghỉ 3h | 休息3h | 3h 휴식",
        "Menstruation": "Rest | Nghỉ | 经期 | 생리"
    }
    status_text = STATUS_MAP.get(status, status)
    
    # Nhãn đa ngôn ngữ cho các trường khác
    L_CODE = "Code | 码 | 코드"
    L_LOC = "Loc | 地点 | 위치"
    L_LINK = "Link | 链接 | 링크"
    # -------------------------------
    # 4. Gửi báo cáo vào kênh công khai
    sent_reports = [] # Danh sách lưu ID để ghi bulk vào GSheet
    
  

    # --- BÁO CÁO CHO TRẠNG THÁI AVAILABLE (CẬP NHẬT THÊM ĐỊA ĐIỂM) ---
    if status == "Available" and emp_link:
        # Nếu có link: Hiển thị Trạng thái, Địa điểm và Link bấm được
        report_text = (
            f"<b>🟢 {status_text} 🟢</b>\n"
            f"👤 {L_CODE}: <code>{emp_code}</code>\n"
            f"📍 {L_LOC}: {location}\n"
            f'<a href="{emp_link}">{emp_link}</a>'
        )



    elif status == "Available":
        # Nếu không có link: Hiển thị Trạng thái, Địa điểm và Mã nhân viên
        report_text = (
            f"<b>🟢 {status_text} 🟢</b>\n"
            f"👤 {L_CODE}: <code>{emp_code}</code>\n"
            f"📍 {L_LOC}: {location}\n"
            f"🔗 {L_LINK}: No link"
           
        )
    
    
    
    else:
        # Các trạng thái khác: Hiển thị đa ngôn ngữ đầy đủ
        report_text = (
            f"📢 <b>STAFF UPDATE</b>\n"
            f"👤 {L_CODE}: <code>{emp_code}</code>\n"
            f"📍 {L_LOC}: {location}\n"
            f"🕒 Status: <b>{status_text}</b>"
        )
        if emp_link:
            report_text += f"\n🔗 <b>{L_LINK}:</b> {emp_link}"


    # --- ĐOẠN PHÂN TÍCH LINK TELEGRAM THÔNG MINH (CHỐNG CRASH) ---
    is_tg_link = False
    source_chat = None
    source_msg_id = None

    if emp_link and "t.me/" in emp_link:
        try:
            # Loại bỏ phần dấu gạch chéo cuối cùng nếu có và chia nhỏ link
            clean_link = emp_link.strip().split("?")[0]
            parts = clean_link.split("t.me/")[1].split("/")
            
            if len(parts) >= 2:
                # Trường hợp 1: Link kênh Private kín (Dạng t.me/c/ID_KENH/ID_TIN_NHAN)
                if parts[0] == "c" and len(parts) >= 3:
                    # Trong Telegram API, ID kênh Private bắt buộc phải bắt đầu bằng số -100
                    source_chat = f"-100{parts[1]}"
                    source_msg_id = int(parts[2])
                    is_tg_link = True
                
                # Trường hợp 2: Link kênh Public công khai (Dạng t.me/USER_NAME/ID_TIN_NHAN)
                elif parts[0] != "c":
                    source_chat = f"@{parts[0]}"
                    source_msg_id = int(parts[1])
                    is_tg_link = True
                    
        except Exception as e:
            print(f"⚠️ Không thể phân tích link Telegram: {e}")

    # --- ĐOẠN VÒNG LẶP GỬI/CHUYỂN PHÁT TIN NHẮN ---
    for channel in CHANNELS:
        try:
            # TRƯỜNG HỢP 1: CHUYỂN PHÁT ẢNH GỐC TỪ KÊNH NGUỒN (COPIED MEDIA)
            if is_tg_link and source_chat and source_msg_id:
                sent_msg = await context.bot.copy_message(
                    chat_id=channel,
                    from_chat_id=source_chat,
                    message_id=source_msg_id,
                    caption=report_text, # Đè text báo ca đầy đủ mã nhân viên vào caption ảnh
                    parse_mode='HTML'
                )
                print(f"🚀 Đã chuyển phát ảnh gốc từ {source_chat} sang kênh {channel}")

            # TRƯỜNG HỢP 2: GỬI TIN NHẮN VĂN BẢN (LINK YOUTUBE HOẶC TEXT THUẦN)
            else:
                preview_settings = LinkPreviewOptions(
                    is_disabled=False,
                    prefer_large_media=True,
                    show_above_text=False
                )
                sent_msg = await context.bot.send_message(
                    chat_id=channel, 
                    text=report_text, 
                    parse_mode='HTML',
                    link_preview_options=preview_settings
                )
                print(f"✅ Đã gửi tin nhắn báo ca thường đến {channel}")
            
            sent_reports.append({"channel_id": channel, "message_id": sent_msg.message_id})
           
        except Exception as e:
            print(f"❌ Lỗi xử lý tại kênh {channel}: {e}")













    # Cập nhật ID tin nhắn mới nhất vào sheet (Để lần sau xóa)
    if sent_reports:
        save_active_reports_bulk(emp_code, sent_reports)

    # 5. Thiết lập nhắc nhở (Logic Scheduler)
    setup_reminders(context, query.from_user.id, status)

   

    # --- THAY THẾ ĐOẠN SUBPROCESS CŨ BẰNG ASYNC SUBPROCESS (DÒNG ~235) ---
    try:
        import asyncio
        # Chạy ngầm sync_calendar hoàn toàn bất đồng bộ, không làm nghẽn luồng nhận ca của Bot
        asyncio.create_task(
            asyncio.create_subprocess_exec(
                sys.executable, "sync_calendar.py",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
        )
        logging.info("🚀 Đã kích hoạt tiến trình chạy ngầm sync_calendar.py thành công")
    except Exception as e:
        logging.error(f"❌ Không thể kích hoạt tiến trình chạy ngầm Calendar: {e}")

    return ConversationHandler.END

 












async def send_location_reminder(context: ContextTypes.DEFAULT_TYPE):
    """Gửi nhắc nhở nếu người dùng quên chọn Địa điểm"""
    text = "⚠️ <b>REMINDER:</b> You haven't selected a <b>Location</b> yet!\n\nPlease click a location button in the message above to complete your report."
    await context.bot.send_message(chat_id=context.job.chat_id, text=text, parse_mode='HTML')

def setup_reminders(context, user_id, status):
    if not context.job_queue:
        return
    # Hủy các nhắc nhở cũ của người dùng này
    current_jobs = context.job_queue.get_jobs_by_name(str(user_id))
    for job in current_jobs:
        job.schedule_removal()
    
    now = datetime.now()
    
    # Logic nhắc nhở theo trạng thái
    if status == "Not Available" or status == "Rest 3 hour":
        context.job_queue.run_once(send_reminder, timedelta(hours=3), chat_id=user_id, name=str(user_id))
    elif status == "Rest 1 hour":
        context.job_queue.run_once(send_reminder, timedelta(hours=1), chat_id=user_id, name=str(user_id))
    elif status == "Off duty":
        # Nhắc vào 6 PM ngày mai
        tomorrow_6pm = datetime.combine(now.date() + timedelta(days=1), time(18, 0))
        context.job_queue.run_once(send_reminder, tomorrow_6pm, chat_id=user_id, name=str(user_id))
    elif status == "Menstruation":
        # Nhắc vào 6 PM sau 3 ngày
        future_6pm = datetime.combine(now.date() + timedelta(days=3), time(18, 0))
        context.job_queue.run_once(send_reminder, future_6pm, chat_id=user_id, name=str(user_id))
    
    # Nhắc nhở mặc định 6 PM hàng ngày (trừ khi là Menstruation đã set ở trên)
    if status != "Menstruation":
        daily_6pm = datetime.combine(now.date(), time(18, 0))
        if now.time() > time(18, 0):
            daily_6pm += timedelta(days=1)
        context.job_queue.run_once(send_reminder, daily_6pm, chat_id=user_id, name=str(user_id))

async def send_reminder(context: ContextTypes.DEFAULT_TYPE):
    await context.bot.send_message(chat_id=context.job.chat_id, text="Please update your status! Use /start to begin.")

async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Hàm tự động bắt lỗi và báo về cho Admin"""
    logging.error("Exception while handling an update:", exc_info=context.error)

    # Lấy nội dung lỗi (traceback)
    tb_list = traceback.format_exception(None, context.error, context.error.__traceback__)
    tb_string = "".join(tb_list)

    # Gom thông tin tin nhắn gây lỗi (nếu có)
    update_str = update.to_dict() if isinstance(update, Update) else str(update)
    
    message = (
        f"🚨 <b>BOT ERROR REPORT</b> 🚨\n\n"
        f"<b>Error:</b> <code>{html.escape(str(context.error))}</code>\n\n"
        f"<b>Traceback:</b>\n<code>{html.escape(tb_string[-3000:])}</code>"
    )

    # Gửi cho Admin
    if ADMIN_CHAT_ID:
        try:
            await context.bot.send_message(chat_id=ADMIN_CHAT_ID, text=message, parse_mode='HTML')
        except Exception as e:
            print(f"Không thể gửi báo lỗi cho Admin: {e}")



async def clear_and_remind_location(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    TRIZ Principle 11 (Pre-prepared countermeasure): 
    Intercepts any typed text/media during location selection, 
    deletes it instantly, and warns the employee in English.
    """
    try:
        # Xóa ngay tin nhắn tay của nhân viên để dọn sạch khung chat
        await update.message.delete()
    except Exception:
        pass
        
    warning_text = (
        "⚠️ <b>WARNING: INCOMPLETE ATTENDANCE REPORT!</b>\n\n"
        "❌ Manual text typing is NOT allowed during this step.\n"
        "👉 Please <b>CLICK THE LOCATION BUTTON</b> in the menu above to finish your report."
    )
    
    # Gửi thông báo cảnh báo bằng tiếng Anh
    warning_msg = await update.message.reply_text(text=warning_text, parse_mode='HTML')
    
    # Đề phòng rác phòng chat: Đặt lịch xóa tin nhắn cảnh báo sau 8 giây
    if context.job_queue:
        context.job_queue.run_once(
            delete_temporary_message,
            timedelta(seconds=8),
            chat_id=warning_msg.chat_id,
            data=warning_msg.message_id,
            name=f"del_warn_{warning_msg.message_id}"
        )

async def delete_temporary_message(context: ContextTypes.DEFAULT_TYPE):
    """Hàm bổ trợ chạy ngầm để xóa tin nhắn cảnh báo an toàn"""
    try:
        await context.bot.delete_message(chat_id=context.job.chat_id, message_id=context.job.data)
    except Exception:
        pass

def main():
    # 1. Chạy Flask Server ở thread riêng cho Render Health Check
    threading.Thread(target=RUN_FLASK, daemon=True).start()

    # 2. Khởi tạo Application Telegram Bot
    app = Application.builder().token(BOT_TOKEN).build()
    
    # 3. Đăng ký hàm tự động báo lỗi về cho Admin
    app.add_error_handler(error_handler)
    
    # 4. Cấu hình luồng hội thoại thông minh (Đã ép bộ lọc chặn chữ tiếng Anh)
    conv_handler = ConversationHandler(
        entry_points=[CommandHandler("start", START)],
        states={
            CHOOSING_STATUS_: [CallbackQueryHandler(STATUS_CALLBACK)],
            
          
            
                    
            CHOOSING_LOCATION_: [
                        CallbackQueryHandler(location_callback),
                        # BẪY AN TOÀN: Nếu gõ chữ/gửi ảnh thì chặn, nhưng nếu gõ lệnh /start thì cho qua để reset ca mới
                        MessageHandler(
                            (filters.TEXT | filters.COMMAND | filters.PHOTO | filters.Sticker.ALL) & ~filters.Regex(r"^/start$"), 
                            clear_and_remind_location
                )
            ],
                    
            
        },
        fallbacks=[CommandHandler("start", START)],
    )

    

    # 5. Kích hoạt Handler và bắt đầu chạy nhận sự kiện
    app.add_handler(conv_handler)
    # Người lạ / người đã bị đuổi việc nhắn bất kì nội dung gì cũng nhận câu trả lời tiếng Anh
    app.add_handler(MessageHandler(filters.ALL, tra_loi_nguoi_la))
    print("🚀 BOT ĐÃ KHỞI CHẠY VÀ ĐANG QUÉT TIẾN TRÌNH...")
    app.run_polling()

if __name__ == '__main__':
    main()
