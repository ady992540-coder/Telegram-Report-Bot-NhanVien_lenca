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
from gsheet_handler import update_attendance_sheet

from telegram import Update, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import MessageHandler, filters

# Setup Flask for Render Health Check
server = Flask(__name__)

@server.route('/')
def home():
    return "Bot is running!"

def run_flask():
    # Render cung cấp cổng qua biến môi trường PORT
    port = int(os.environ.get("PORT", 8080))
    server.run(host='0.0.0.0', port=port)

# Thiết lập Log
logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)

# Trạng thái hội thoại
CHOOSING_STATUS, CHOOSING_LOCATION = range(2)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [InlineKeyboardButton("🟢 AVAILABLE (READY) 🟢", callback_data='Available')],
        [InlineKeyboardButton("🔴 NOT AVAILABLE 🔴", callback_data='Not Available')],
        [InlineKeyboardButton("🌙 OFF DUTY (SLEEP) 🌙", callback_data='Off duty')],
        [InlineKeyboardButton("⏳ REST 1 HOUR ⏳", callback_data='Rest 1 hour')],
        [InlineKeyboardButton("⌛ REST 3 HOUR ⌛", callback_data='Rest 3 hour')],
        [InlineKeyboardButton("🏥 MENSTRUATION 🏥", callback_data='Menstruation')],
    ]

    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text("✨ **WHAT IS YOUR STATUS NOW?** ✨", reply_markup=reply_markup,parse_mode='Markdown')
    return CHOOSING_STATUS

async def status_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    context.user_data['status'] = query.data
    
    # Layout 12 địa điểm chia làm 4 dòng như yêu cầu
    location_keyboard  = [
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
    reply_markup = InlineKeyboardMarkup(location_keyboard )

    await query.edit_message_text(
       
        text=f"✅ Status: {query.data}\n\n✨ **WHERE IS YOUR LOCATION NOW?** ✨",
        reply_markup=reply_markup,
        parse_mode='Markdown'
        )
    return CHOOSING_LOCATION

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
    
    # 4. Gửi báo cáo vào kênh công khai
    if status == "Available":
        if emp_link:
            report_text = f"🟢 **STAFF AVAILABLE** 🟢\n👤 ID: {emp_code}\n📍 Location: {location}\n🔗 Link: {emp_link}"
        else:
            report_text = f"🟢 **STAFF AVAILABLE** 🟢\n👤 ID: {emp_code}\n📍 Location: {location}\n(Không có link)"
    else:
        # Các trạng thái khác thì gửi báo cáo bình thường
        report_text = f"📢 **STAFF UPDATE**\n👤 Code: {emp_code}\n📍 Location: {location}\n🕒 Status: {status}"
        if emp_link:
            report_text += f"\n🔗 **Link:** {emp_link}"

    for channel in CHANNELS:
        try:
            await context.bot.send_message(chat_id=channel, text=report_text, parse_mode='Markdown')
            print(f"✅ Đã gửi báo cáo đến {channel}")
           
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
    threading.Thread(target=run_flask, daemon=True).start()

    app = Application.builder().token(BOT_TOKEN).build()
    
    conv_handler = ConversationHandler(
        entry_points=[CommandHandler("start", start)],
        states={

            CHOOSING_STATUS: [CallbackQueryHandler(status_callback)],
            CHOOSING_LOCATION: [CallbackQueryHandler(location_callback)],

        },
        fallbacks=[CommandHandler("start", start)],
    )
    
    app.add_handler(conv_handler)
    app.run_polling()

if __name__ == '__main__':
    main()
