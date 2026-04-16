from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import ContextTypes

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [InlineKeyboardButton("Available", callback_data='status_Available')],
        [InlineKeyboardButton("Not Available (Busy)", callback_data='status_NotAvailable')],
        [InlineKeyboardButton("Off duty", callback_data='status_OffDuty')],
        [InlineKeyboardButton("Rest 1 hour", callback_data='status_Rest1')],
        [InlineKeyboardButton("Rest 3 hour", callback_data='status_Rest3')],
        [InlineKeyboardButton("Menstruation", callback_data='status_Menstruation')],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text("What is your status now?", reply_markup=reply_markup)

# Hàm xử lý khi chọn Status và hỏi Location sẽ được viết tiếp tục ở đây...