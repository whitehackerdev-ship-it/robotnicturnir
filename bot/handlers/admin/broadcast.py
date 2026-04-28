from __future__ import annotations

import asyncio
from datetime import datetime

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.filters import IsAdmin, PrivateChatFilter
from bot.keyboards.admin_kb import broadcast_confirm_kb
from bot.states import BroadcastStates
from bot.utils.db import Database
from bot.utils.sanitize import sanitize_text

router = Router(name="admin_broadcast")
router.message.filter(IsAdmin(), PrivateChatFilter())
router.callback_query.filter(IsAdmin())


def _format_datetime(value: datetime | None = None) -> str:
    current = value or datetime.now()
    return current.strftime("%d.%m.%Y %H:%M")


@router.callback_query(F.data == "admin_broadcast")
async def start_broadcast(callback: CallbackQuery, state: FSMContext, db: Database) -> None:
    count = await db.count_participants()
    await state.clear()
    await state.set_state(BroadcastStates.waiting_broadcast)
    await state.update_data(recipient_count=count)
    await callback.answer()
    await callback.message.answer(
        "📣 Barcha foydalanuvchilarga xabar yuborish\n\n"
        f"Hozir {count} ta foydalanuvchi mavjud.\n\n"
        "⚠️ Diqqat: Xabar HAMMA ga yuboriladi!\n\n"
        "Yuboriladigan xabar matnini kiriting:"
    )


@router.message(BroadcastStates.waiting_broadcast)
async def preview_broadcast(message: Message, state: FSMContext) -> None:
    message_text = sanitize_text(message.text, max_length=4096)
    if not message_text:
        await message.answer("Faqat matn ko'rinishidagi xabar yuboring.")
        return

    data = await state.get_data()
    await state.update_data(message_text=message_text)
    await state.set_state(BroadcastStates.broadcast_confirm)
    await message.answer(
        "📣 Xabar ko'rinishi:\n\n"
        f"\"{message_text}\"\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"📊 Qabul qiluvchilar: {data['recipient_count']} kishi\n\n"
        "Yuborilsinmi?",
        reply_markup=broadcast_confirm_kb(),
    )


@router.callback_query(F.data == "admin_broadcast_cancel")
async def cancel_broadcast(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.answer()
    await callback.message.answer("❌ Xabar yuborish bekor qilindi.")


@router.callback_query(BroadcastStates.broadcast_confirm, F.data == "admin_broadcast_yes")
async def send_broadcast(
    callback: CallbackQuery,
    state: FSMContext,
    db: Database,
    bot: Bot,
) -> None:
    data = await state.get_data()
    message_text = data.get("message_text")
    if not message_text:
        await callback.answer("Xabar topilmadi.", show_alert=True)
        return

    recipients = await db.get_participant_recipients()
    sent = 0
    failed = 0
    broadcast_text = (
        "📣 Robotnic ma'muriyatidan xabar:\n\n"
        f"{message_text}\n\n"
        "─────────────────────\n"
        "© Robotnic"
    )

    await callback.answer("Yuborilmoqda...")
    for telegram_id in recipients:
        try:
            await bot.send_message(telegram_id, broadcast_text)
            sent += 1
        except TelegramForbiddenError:
            failed += 1
            await db.mark_user_blocked(telegram_id, blocked=True)
        except TelegramBadRequest:
            failed += 1

        await asyncio.sleep(0.05)

    await db.log_broadcast(
        admin_telegram_id=callback.from_user.id,
        message_text=message_text,
        total_count=len(recipients),
        sent_count=sent,
        failed_count=failed,
    )
    await state.clear()
    await callback.message.answer(
        "✅ Xabar yuborildi!\n\n"
        "📊 Natijalar:\n"
        f"   ✅ Muvaffaqiyatli: {sent} ta\n"
        f"   ❌ Bot bloklangan: {failed} ta\n\n"
        f"📅 Yuborildi: {_format_datetime()}"
    )
