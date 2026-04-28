from __future__ import annotations

from datetime import datetime

from aiogram import Bot, F, Router
from aiogram.enums import ChatMemberStatus
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.filters import IsAdmin, PrivateChatFilter
from bot.keyboards.admin_kb import channels_admin_kb
from bot.states import AdminChannelStates
from bot.utils.db import Database
from bot.utils.sanitize import sanitize_text

router = Router(name="admin_channels")
router.message.filter(IsAdmin(), PrivateChatFilter())
router.callback_query.filter(IsAdmin())


def _format_datetime(value: datetime | None = None) -> str:
    current = value or datetime.now()
    return current.strftime("%d.%m.%Y %H:%M")


def _channels_text(channels: list[dict[str, str | int | None]]) -> str:
    if channels:
        lines = [
            f"{index}. {channel['title']} — {channel['chat_id']}"
            for index, channel in enumerate(channels, start=1)
        ]
        body = "\n".join(lines)
    else:
        body = "Hozircha faol kanallar yo'q."

    return (
        "📢 Faol kanallar ro'yxati:\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"{body}\n"
        "━━━━━━━━━━━━━━━━━━━━"
    )


@router.callback_query(F.data == "admin_channels")
async def admin_channels(callback: CallbackQuery, db: Database) -> None:
    channels = await db.list_active_channels()
    await callback.answer()
    await callback.message.edit_text(_channels_text(channels), reply_markup=channels_admin_kb(channels))


@router.callback_query(F.data == "admin_add_channel")
async def admin_add_channel(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(AdminChannelStates.waiting_channel)
    await callback.answer()
    await callback.message.answer(
        "📢 Yangi kanal qo'shish\n\n"
        "Kanal ID yoki username ni yuboring.\n\n"
        "Misollar:\n"
        "  @robotnic\n"
        "  -1001234567890\n\n"
        "⚠️ Bot kanalga admin bo'lishi shart!"
    )


async def _resolve_channel(bot: Bot, raw_value: str) -> tuple[int, str, str | None, str | None]:
    candidate: str | int = raw_value.strip()
    if candidate.lstrip("-").isdigit():
        candidate = int(candidate)

    chat = await bot.get_chat(candidate)
    me = await bot.get_me()
    member = await bot.get_chat_member(chat.id, me.id)

    if member.status not in {ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR}:
        raise PermissionError("Bot is not admin in the channel")

    username = getattr(chat, "username", None)
    invite_link = f"https://t.me/{username}" if username else None
    return chat.id, chat.title or username or str(chat.id), username, invite_link


@router.message(AdminChannelStates.waiting_channel)
async def process_channel_input(
    message: Message,
    state: FSMContext,
    db: Database,
    bot: Bot,
) -> None:
    raw_value = sanitize_text(message.text, max_length=128)
    if not raw_value:
        await message.answer(
            "❌ Xato!\n\n"
            "Bot bu kanalga admin emas yoki kanal topilmadi.\n"
            "Botni kanal adminiga qo'shing va qayta urinib ko'ring."
        )
        return

    try:
        chat_id, title, username, invite_link = await _resolve_channel(bot, raw_value)
        await db.add_channel(
            chat_id=chat_id,
            title=title,
            username=username,
            invite_link=invite_link,
        )
    except (PermissionError, TelegramBadRequest, TelegramForbiddenError):
        await message.answer(
            "❌ Xato!\n\n"
            "Bot bu kanalga admin emas yoki kanal topilmadi.\n"
            "Botni kanal adminiga qo'shing va qayta urinib ko'ring."
        )
        return

    await state.clear()
    await message.answer(
        "✅ Kanal muvaffaqiyatli qo'shildi!\n\n"
        f"📢 Kanal: {title}\n"
        f"🆔 ID: {chat_id}\n"
        f"📅 Qo'shildi: {_format_datetime()}"
    )


@router.callback_query(F.data.startswith("admin_del_channel_"))
async def delete_channel(callback: CallbackQuery, db: Database) -> None:
    channel_id = int(callback.data.removeprefix("admin_del_channel_"))
    await db.deactivate_channel(channel_id)
    channels = await db.list_active_channels()
    await callback.answer("✅ Kanal o'chirildi")
    await callback.message.edit_text(_channels_text(channels), reply_markup=channels_admin_kb(channels))
