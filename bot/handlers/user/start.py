from __future__ import annotations

from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from bot.config import Config
from bot.filters import PrivateChatFilter
from bot.keyboards.user_kb import registration_start_kb
from bot.utils.db import Database

router = Router(name="user_start")
router.message.filter(PrivateChatFilter())


@router.message(CommandStart())
async def cmd_start(
    message: Message,
    state: FSMContext,
    db: Database,
    config: Config,
) -> None:
    await state.clear()

    is_admin = message.from_user.id in config.superadmin_ids
    user = await db.upsert_user(message.from_user, is_admin=is_admin)
    participant = await db.get_participant_by_telegram_id(message.from_user.id)

    if participant:
        await message.answer(
            "ℹ️ Siz allaqachon ro'yxatdan o'tgansiz!\n\n"
            f"Ismingiz: {participant['first_name']}\n"
            f"Familiyangiz: {participant['last_name']}\n"
            f"Telefon: {participant['phone']}\n\n"
            "Turnir haqida yangiliklar uchun kanalimizni kuzatib boring. Omad! 🚀"
        )
        return

    await message.answer(
        "🎓 Robotnic — Turnirga Xush Kelibsiz!\n\n"
        "Assalomu alaykum! 👋\n\n"
        "Ushbu bot orqali Robotnic turniri ishtirokchilarini ro'yxatdan o'tkazish amalga oshiriladi.\n\n"
        "Ro'yxatdan o'tish uchun quyidagi tugmani bosing:",
        reply_markup=registration_start_kb(),
    )
    await db.ensure_lead(
        user_id=user["id"],
        full_name=message.from_user.full_name,
        phone=user["phone"],
        source="bot_start",
    )
