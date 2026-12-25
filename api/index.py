import io
import os
from fastapi import FastAPI, Request
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import BufferedInputFile, Message, Update
from motor.motor_asyncio import AsyncIOMotorClient
from openpyxl import Workbook

BOT_TOKEN = os.environ["BOT_TOKEN"]
MONGO_URL = os.environ["MONGO_URL"]
DB_NAME = os.getenv("MONGO_DB_NAME", "tg_test_bot")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

mongo_client = AsyncIOMotorClient(MONGO_URL)
db = mongo_client[DB_NAME]
users_col = db["users"]

app = FastAPI()


@dp.message(Command("start"))
async def cmd_start(message: Message) -> None:
    user = message.from_user
    await users_col.update_one(
        {"telegram_id": user.id},
        {
            "$set": {
                "telegram_id": user.id,
                "username": user.username,
                "full_name": user.full_name,
            },
            "$setOnInsert": {"notes": []},
        },
        upsert=True,
    )
    await message.answer(
        "Bot ishlayapti!\n"
        "• /stats — bazadagi foydalanuvchilar soni\n"
        "• /excel — Excel fayl olish\n"
        "• Ixtiyoriy matn yuboring — bazaga saqlayman."
    )


@dp.message(Command("stats"))
async def cmd_stats(message: Message) -> None:
    count = await users_col.count_documents({})
    await message.answer(f"Bazadagi foydalanuvchilar soni: {count}")


@dp.message(Command("excel"))
async def cmd_excel(message: Message) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "Users"
    ws.append(["Telegram ID", "Username", "Full Name"])

    async for doc in users_col.find({}, {"_id": 0}):
        ws.append([
            doc.get("telegram_id"),
            doc.get("username") or "",
            doc.get("full_name") or "",
        ])

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)

    file = BufferedInputFile(buf.read(), filename="users.xlsx")
    await message.answer_document(file, caption="Foydalanuvchilar ro'yxati")


@dp.message(F.text)
async def save_note(message: Message) -> None:
    await users_col.update_one(
        {"telegram_id": message.from_user.id},
        {"$push": {"notes": message.text}},
        upsert=True,
    )
    await message.answer("Saqlandi.")


@app.get("/")
async def health_check():
    return {"status": "ok"}


@app.post("/api/index")
@app.post("/")
async def telegram_webhook(request: Request):
    data = await request.json()
    update = Update.model_validate(data, context={"bot": bot})
    await dp.feed_update(bot, update)
    return {"ok": True}
