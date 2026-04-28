from __future__ import annotations

import re

from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.config import Config
from bot.filters import PrivateChatFilter
from bot.keyboards.user_kb import (
    channels_kb,
    confirmation_kb,
    phone_kb,
    remove_kb,
)
from bot.states import RegistrationStates
from bot.utils.channel_check import check_user_channels
from bot.utils.db import Database
from bot.utils.sanitize import sanitize_text

router = Router(name="user_registration")
router.message.filter(PrivateChatFilter())

NAME_RE = re.compile(r"^[a-zA-ZА-Яа-яЁёʻʼ']{2,}$")
PHONE_RE = re.compile(r"^\+998[0-9]{9}$")


def _channels_text(channels: list[dict[str, str | int | None]]) -> str:
    lines = [f"{index}. {channel['title']}" for index, channel in enumerate(channels, start=1)]
    return (
        "⚠️ Diqqat!\n\n"
        "Ro'yxatdan o'tish uchun avval quyidagi kanallarga a'zo bo'lishingiz shart:\n\n"
        f"{chr(10).join(lines)}\n\n"
        "✅ A'zo bo'lgach, «Tekshirish» tugmasini bosing."
    )


async def _start_registration(message: Message, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(RegistrationStates.waiting_first_name)
    await state.update_data(
        telegram_id=message.from_user.id,
        username=message.from_user.username,
    )
    await message.answer(
        "✍️ Ro'yxatdan o'tish boshlandi!\n\n"
        "Iltimos, quyidagi ma'lumotlarni kiriting.\n\n"
        "📌 1-qadam: Ismingizni kiriting.\n\n"
        "Faqat haqiqiy ismingizni yozing."
    )


def _normalize_phone(raw_phone: str) -> str:
    phone = sanitize_text(raw_phone, max_length=20)
    if phone.startswith("998") and len(phone) == 12:
        phone = f"+{phone}"
    return phone


def _confirmation_text(first_name: str, last_name: str, phone: str) -> str:
    return (
        "📋 Ma'lumotlarni tekshiring:\n\n"
        f"👤 Ism:      {first_name}\n"
        f"👥 Familiya: {last_name}\n"
        f"📱 Telefon:  {phone}\n\n"
        "Ma'lumotlar to'g'rimi?"
    )


async def _handle_channel_gate(
    *,
    target_message: Message,
    bot: Bot,
    user_id: int,
) -> bool:
    all_joined, missing_channels = await check_user_channels(bot, user_id)
    if all_joined:
        return True

    await target_message.answer(
        _channels_text(missing_channels),
        reply_markup=channels_kb(missing_channels),
    )
    return False


@router.callback_query(F.data == "registration:start")
async def start_registration(
    callback: CallbackQuery,
    state: FSMContext,
    db: Database,
    config: Config,
    bot: Bot,
) -> None:
    await callback.answer()
    await db.upsert_user(callback.from_user, is_admin=callback.from_user.id in config.superadmin_ids)

    participant = await db.get_participant_by_telegram_id(callback.from_user.id)
    if participant:
        await callback.message.answer(
            "ℹ️ Siz allaqachon ro'yxatdan o'tgansiz!\n\n"
            f"Ismingiz: {participant['first_name']}\n"
            f"Familiyangiz: {participant['last_name']}\n"
            f"Telefon: {participant['phone']}\n\n"
            "Turnir haqida yangiliklar uchun kanalimizni kuzatib boring. Omad! 🚀"
        )
        return

    if not await _handle_channel_gate(
        target_message=callback.message,
        bot=bot,
        user_id=callback.from_user.id,
    ):
        return

    user = await db.upsert_user(callback.from_user, is_admin=callback.from_user.id in config.superadmin_ids)
    await db.ensure_lead(
        user_id=user["id"],
        full_name=callback.from_user.full_name,
        phone=user["phone"],
        source="registration_started",
    )
    await _start_registration(callback.message, state)


@router.callback_query(F.data == "registration:check_channels")
async def recheck_channels(
    callback: CallbackQuery,
    state: FSMContext,
    db: Database,
    config: Config,
    bot: Bot,
) -> None:
    await callback.answer()
    if not await _handle_channel_gate(
        target_message=callback.message,
        bot=bot,
        user_id=callback.from_user.id,
    ):
        return

    user = await db.upsert_user(callback.from_user, is_admin=callback.from_user.id in config.superadmin_ids)
    await db.ensure_lead(
        user_id=user["id"],
        full_name=callback.from_user.full_name,
        phone=user["phone"],
        source="channel_check_passed",
    )
    await _start_registration(callback.message, state)


@router.message(RegistrationStates.waiting_first_name, F.text)
async def waiting_first_name(message: Message, state: FSMContext) -> None:
    first_name = sanitize_text(message.text, max_length=64)
    if not NAME_RE.fullmatch(first_name):
        await message.answer(
            "❌ Noto'g'ri format!\n\n"
            "Ism faqat harflardan iborat bo'lishi kerak.\n\n"
            "📌 Ismingizni qaytadan kiriting:"
        )
        return

    await state.update_data(first_name=first_name)
    await state.set_state(RegistrationStates.waiting_last_name)
    await message.answer(
        "✅ Ism qabul qilindi!\n\n"
        "📌 2-qadam: Familiyangizni kiriting."
    )


@router.message(RegistrationStates.waiting_last_name, F.text)
async def waiting_last_name(message: Message, state: FSMContext) -> None:
    last_name = sanitize_text(message.text, max_length=64)
    if not NAME_RE.fullmatch(last_name):
        await message.answer(
            "❌ Noto'g'ri format!\n\n"
            "Familiya faqat harflardan iborat bo'lishi kerak.\n\n"
            "📌 Familiyangizni qaytadan kiriting:"
        )
        return

    await state.update_data(last_name=last_name)
    await state.set_state(RegistrationStates.waiting_phone)
    await message.answer(
        "✅ Familiya qabul qilindi!\n\n"
        "📌 3-qadam: Telefon raqamingizni yuboring.\n\n"
        "Tugmani bosing yoki raqamni qo'lda kiriting:\n"
        "Format: +998XXXXXXXXX",
        reply_markup=phone_kb(),
    )


@router.message(RegistrationStates.waiting_phone, F.contact)
@router.message(RegistrationStates.waiting_phone, F.text)
async def waiting_phone(message: Message, state: FSMContext) -> None:
    if message.contact and message.contact.user_id not in (None, message.from_user.id):
        await message.answer(
            "❌ Noto'g'ri telefon raqami!\n\n"
            "Iltimos, quyidagi formatda kiriting:\n"
            "+998901234567\n\n"
            "Yoki «📱 Raqamni avtomatik yuborish» tugmasini bosing."
        )
        return

    raw_phone = message.contact.phone_number if message.contact else (message.text or "")
    phone = _normalize_phone(raw_phone)
    if not PHONE_RE.fullmatch(phone):
        await message.answer(
            "❌ Noto'g'ri telefon raqami!\n\n"
            "Iltimos, quyidagi formatda kiriting:\n"
            "+998901234567\n\n"
            "Yoki «📱 Raqamni avtomatik yuborish» tugmasini bosing."
        )
        return

    await state.update_data(phone=phone)
    data = await state.get_data()
    await state.set_state(RegistrationStates.confirmation)
    await message.answer(
        _confirmation_text(data["first_name"], data["last_name"], phone),
        reply_markup=confirmation_kb(),
    )
    await message.answer("\u2060", reply_markup=remove_kb())


@router.callback_query(RegistrationStates.confirmation, F.data == "registration:confirm_yes")
async def confirmation_yes(
    callback: CallbackQuery,
    state: FSMContext,
    db: Database,
    config: Config,
) -> None:
    data = await state.get_data()
    if not data:
        await callback.answer()
        return

    await callback.answer()
    await db.upsert_user(callback.from_user, is_admin=callback.from_user.id in config.superadmin_ids)
    await db.create_participant(
        telegram_id=callback.from_user.id,
        username=callback.from_user.username,
        first_name=data["first_name"],
        last_name=data["last_name"],
        phone=data["phone"],
    )
    await state.clear()
    await callback.message.answer(
        "🎉 Tabriklaymiz!\n\n"
        "Siz Robotnic turniriga muvaffaqiyatli ro'yxatdan o'tdingiz!\n\n"
        "📌 Sizning ma'lumotlaringiz:\n"
        f"   Ism: {data['first_name']} {data['last_name']}\n"
        f"   Tel: {data['phone']}\n\n"
        "📢 Turnir jadvali va yangiliklar uchun kanalimizni kuzating: @robotnic\n\n"
        "Omad tilaymiz! 🚀"
    )


@router.callback_query(RegistrationStates.confirmation, F.data == "registration:confirm_no")
async def confirmation_no(callback: CallbackQuery, state: FSMContext) -> None:
    current_data = await state.get_data()
    preserved = {
        "telegram_id": current_data.get("telegram_id"),
        "username": current_data.get("username"),
    }
    await state.clear()
    await state.set_state(RegistrationStates.waiting_first_name)
    await state.update_data(**preserved)
    await callback.answer()
    await callback.message.answer(
        "🔄 Qaytadan boshlanmoqda...\n\n"
        "📌 1-qadam: Ismingizni kiriting."
    )
