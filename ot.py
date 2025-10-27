import logging
import sqlite3
from datetime import datetime
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import CommandStart, Command

API_TOKEN = "8304341791:AAGp1A4Cz3S3-ZdIVbCalSWLpDSqCSCnJDo"   # Tokenni shu yerga qo'y
ADMIN_ID = 7452424294
ADMIN_USERNAME = "@nb_adminbyit"
CHANNEL_LINK = "@nb_kimyo"

logging.basicConfig(level=logging.INFO)
bot = Bot(token=API_TOKEN)
dp = Dispatcher()

# --- SQLite baza ---
conn = sqlite3.connect("messages.db", check_same_thread=False)
cursor = conn.cursor()
cursor.execute("""
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    username TEXT,
    text TEXT,
    time TEXT
)
""")
cursor.execute("""
CREATE TABLE IF NOT EXISTS ratings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    rating INTEGER,
    reason TEXT,
    time TEXT
)
""")
conn.commit()

def save_message(user_id, username, text, time):
    cursor.execute("INSERT INTO messages (user_id, username, text, time) VALUES (?,?,?,?)",
                   (user_id, username, text, time))
    conn.commit()

def save_rating(user_id, rating, reason):
    time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute("INSERT INTO ratings (user_id, rating, reason, time) VALUES (?,?,?,?)",
                   (user_id, rating, reason, time))
    conn.commit()

def get_last_messages(limit=30):
    cursor.execute("SELECT id, user_id, username, text, time FROM messages ORDER BY id DESC LIMIT ?", (limit,))
    return cursor.fetchall()

# --- Reply jarayonlari ---
pending_reply = {}
pending_reason = {}

# === HANDLERLAR ===

@dp.message(CommandStart())
async def start(message: Message):
    if message.from_user.id == ADMIN_ID:
        await message.answer("👋 Salom, admin! /admin orqali xabarlarni ko‘rishingiz yoki /broadcast bilan e’lon yuborishingiz mumkin.")
    else:
        await message.answer("👋 Salom! Menga xabar yuboring, admin ko‘radi va javob beradi.")

@dp.message(F.from_user.id != ADMIN_ID)
async def user_message(message: Message):
    user_id = message.from_user.id
    username = message.from_user.username or message.from_user.first_name or "NoUsername"
    text = message.text
    time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    save_message(user_id, username, text, time)

    await bot.send_message(ADMIN_ID,
        f"📩 Yangi xabar!\n👤 @{username}\n🆔 {user_id}\n🕒 {time}\n💬 {text}"
    )
    await message.answer("✅ Xabaringiz qabul qilindi. Admin tez orada javob beradi.")

@dp.message(Command("admin"))
async def admin_panel(message: Message):
    if message.from_user.id != ADMIN_ID:
        return
    rows = get_last_messages()
    if not rows:
        await message.answer("📭 Hozircha xabar yo‘q.")
        return

    for row in rows:
        mid, user_id, username, text, time = row
        short = text if len(text) <= 300 else text[:297] + "..."
        caption = f"🆔 {user_id}  👤 @{username}\n🕒 {time}\n💬 {short}"
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✉️ Javob berish", callback_data=f"reply_{user_id}")]
        ])
        await message.answer(caption, reply_markup=kb)

@dp.callback_query(F.data.startswith("reply_"))
async def reply_user(callback: CallbackQuery):
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("Ruxsat yo‘q.", show_alert=True)
        return

    user_id = int(callback.data.split("_")[1])
    pending_reply[ADMIN_ID] = user_id
    await callback.message.answer(f"✏️ Endi foydalanuvchi (ID: {user_id}) ga javob yozing.\nBekor qilish uchun /cancel.")
    await callback.answer()

@dp.message(Command("cancel"))
async def cancel_reply(message: Message):
    if message.from_user.id == ADMIN_ID and ADMIN_ID in pending_reply:
        pending_reply.pop(ADMIN_ID, None)
        await message.answer("❌ Javob jarayoni to‘xtatildi.")
    else:
        await message.answer("Hech qanday aktiv javob yo‘q.")

@dp.message(Command("broadcast"))
async def broadcast_message(message: Message):
    if message.from_user.id != ADMIN_ID:
        return
    text = message.text.replace("/broadcast", "").strip()
    if not text:
        await message.answer("✍️ E’lon matnini yozing: `/broadcast Sizlarga yangilik bor!`")
        return

    cursor.execute("SELECT DISTINCT user_id FROM messages")
    users = [r[0] for r in cursor.fetchall()]
    count = 0
    for uid in users:
        try:
            await bot.send_message(uid, f"📢 {text}")
            count += 1
        except:
            pass
    await message.answer(f"✅ E’lon {count} foydalanuvchiga yuborildi.")

@dp.message(F.from_user.id == ADMIN_ID)
async def admin_reply(message: Message):
    if ADMIN_ID in pending_reply:
        target = pending_reply.pop(ADMIN_ID)
        try:
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="📩 Admin bilan bog‘lanish", url=f"https://t.me/{ADMIN_USERNAME[1:]}")],
                [InlineKeyboardButton(text="⭐️ 1", callback_data=f"rate_1"),
                 InlineKeyboardButton(text="⭐️ 2", callback_data=f"rate_2"),
                 InlineKeyboardButton(text="⭐️ 3", callback_data=f"rate_3"),
                 InlineKeyboardButton(text="⭐️ 4", callback_data=f"rate_4"),
                 InlineKeyboardButton(text="⭐️ 5", callback_data=f"rate_5")]
            ])
            await bot.send_message(
                target,
                f"💬 Admin javobi:\n\n{message.text}\n\n📡 Bizning kanal: {CHANNEL_LINK}",
                reply_markup=keyboard
            )
            await message.answer("✅ Javob yuborildi.")
        except Exception as e:
            await message.answer(f"⚠️ Xatolik: {e}")
    else:
        await message.answer("ℹ️ Javob yuborish uchun /admin buyrug‘idan foydalaning.")

# === Baholash tizimi ===
@dp.callback_query(F.data.startswith("rate_"))
async def handle_rating(callback: CallbackQuery):
    user_id = callback.from_user.id
    rating = int(callback.data.split("_")[1])
    save_rating(user_id, rating, None)
    await callback.answer("Bahoyingiz uchun rahmat!")

    if rating <= 3:
        pending_reason[user_id] = rating
        await bot.send_message(user_id, "😔 Iltimos, past baho sababini yozib qoldiring.")
    else:
        await bot.send_message(user_id, "😊 Fikr bildirganingiz uchun rahmat!")

@dp.message(F.from_user.id != ADMIN_ID)
async def handle_reason(message: Message):
    user_id = message.from_user.id
    if user_id in pending_reason:
        rating = pending_reason.pop(user_id)
        reason = message.text
        save_rating(user_id, rating, reason)
        await message.answer("✍️ Sabab yozganingiz uchun rahmat! Admin buni ko‘radi.")
        await bot.send_message(ADMIN_ID, f"⚠️ @{message.from_user.username} past baho berdi ({rating}⭐️)\nSabab: {reason}")

# === RUN ===
async def main():
    print("🤖 Bot ishga tushdi...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
