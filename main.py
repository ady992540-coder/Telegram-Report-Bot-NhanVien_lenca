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
from config import BOT_TOKEN, CHANNELS
from employee_db import get_employee_code
from gsheet_handler import update_attendance_sheet, save_active_report, get_and_clear_active_reports

from telegram import Update, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import MessageHandler, filters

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

async def START(update: Update, context: ContextTypes.DEFAULT_TYPE):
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
    return CHOOSING_LOCATION_

async def location_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    
    query = update.callback_query # Lấy tín hiệu từ nút bấm Inline

    await query.answer()

    location = query.data
    status = context.user_data.get('status')
    username = query.from_user.username
    
    from employee_db import get_employee_link # Đảm bảo đã import
    # 1. Tìm mã nhân viên
  

    emp_code, emp_link = get_employee_code(username)
    
    # 2. Lưu vào Google Sheet
    success_gsheet = update_attendance_sheet(emp_code, status, location, username)
    if success_gsheet:
        print(f"✅ Đã ghi vào GSheet cho nhân viên {emp_code}")
    
    # 3. Thông báo cho người dùng
    now = datetime.now()

    confirm_msg = (f"✅ **Update Success!**\n\n"
                   f"🆔 Code number: `{emp_code}`\n"
                   f"📊 Status: {status}\n"
                   f"📍 Location: {location}\n"
                   f"🕒 Date: {now.strftime('%Y-%m-%d')} Time: {now.strftime('%H:%M:%S')}")

    await query.edit_message_text(confirm_msg, parse_mode='Markdown')
    
    # --- Logic XÓA TIN NHẮN CŨ ---
    # Lấy danh sách các tin nhắn Available cũ của nhân viên này và xóa đi
    old_reports = get_and_clear_active_reports(emp_code)
    for r in old_reports:
        try:
            await context.bot.delete_message(chat_id=r["channel_id"], message_id=r["message_id"])
            print(f"🗑️ Đã xóa tin nhắn cũ {r['message_id']} tại {r['channel_id']}")
        except Exception as e:
            # Lỗi nếu tin nhắn đã quá 48h hoặc đã bị xóa trước đó
            print(f"⚠️ Không thể xóa tin nhắn {r['message_id']}: {e}")
    # ----------------------------

    # --- BẢNG TRA CỨU ĐA NGÔN NGỮ (VIỆT - TRUNG - HÀN) ---
    STATUS_MAP = {
        "Available": "Available | Sẵn sàng | 有空 | 가능",
        "Not Available": "Busy | Bận | 忙碌 | 바쁨",
        "Off duty": "Off Duty | Tan ca | 下班 | 퇴근",
        "Rest 1 hour": "Rest 1h | Nghỉ 1h | 休息1h | 1h 휴식",
        "Rest 3 hour": "Rest 3h | Nghỉ 3h | 休息3h | 3h 휴식",
        "Menstruation": "Rest | Nghỉ | 经期 | 생리"
    }
    status_text = STATUS_MAP.get(status, status)
    # ---------------------------------------------------

    # 4. Gửi báo cáo vào kênh công khai
    if status == "Available" and emp_link:
        # Quay lại dạng chỉ có link như bạn muốn, dùng HTML để link luôn bấm được
        report_text = f'<b>🟢 {status_text} 🟢</b>\n<a href="{emp_link}">{emp_link}</a>'
        p_mode = 'HTML'
    elif status == "Available":
        report_text = f"<b>🟢 {status_text} 🟢</b>\n👤 ID: <code>{emp_code}</code> (No link)"
        p_mode = 'HTML'
    else:
        # Các trạng thái khác: Hiển thị đa ngôn ngữ
        report_text = f"📢 <b>STAFF UPDATE</b>\n👤 Code: <code>{emp_code}</code>\n📍 Location: {location}\n🕒 Status: <b>{status_text}</b>"
        if emp_link:
            report_text += f"\n🔗 <b>Link:</b> {emp_link}"
        p_mode = 'HTML'

    for channel in CHANNELS:
        try:
            sent_msg = await context.bot.send_message(
                chat_id=channel, 
                text=report_text, 
                parse_mode=p_mode
            )
            print(f"✅ Đã gửi báo cáo đến {channel}")
            
            # Nếu là trạng thái Available, lưu lại ID để sau này xóa
            if status == "Available":
                save_active_report(emp_code, channel, sent_msg.message_id)
           
        except Exception as e:
            print(f"❌ Lỗi gửi kênh {channel}: {e}") # Nếu không thấy tin nhắn, hãy xem lỗi ở đây!

    # 5. Thiết lập nhắc nhở (Logic Scheduler)
    setup_reminders(context, query.from_user.id, status)
    
    return ConversationHandler.END





def setup_reminders(context, user_id, status):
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

def main():
    # Chạy Flask Server ở thread riêng
    threading.Thread(target=RUN_FLASK, daemon=True).start()

    app = Application.builder().token(BOT_TOKEN).build()
    
    conv_handler = ConversationHandler(
        entry_points=[CommandHandler("start", START)],
        states={

            CHOOSING_STATUS_: [CallbackQueryHandler(STATUS_CALLBACK)],
            CHOOSING_LOCATION_: [CallbackQueryHandler(location_callback)],

        },
        fallbacks=[CommandHandler("start", START)],
    )
    
    app.add_handler(conv_handler)
    app.run_polling()

if __name__ == '__main__':
    main()
