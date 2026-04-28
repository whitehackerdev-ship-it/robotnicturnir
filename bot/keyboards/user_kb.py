from __future__ import annotations

from aiogram.types import (
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder, ReplyKeyboardBuilder

ADMIN_PANEL_BUTTON = "Admin panel"
CANCEL_BUTTON = "Cancel"
REGISTRATION_START_BUTTON = "📋 Ro'yxatdan o'tish"
CHECK_CHANNELS_BUTTON = "✅ Tekshirdim"
PHONE_BUTTON = "📱 Raqamni avtomatik yuborish"
CONFIRM_BUTTON = "✅ Ha, to'g'ri"
RESTART_BUTTON = "❌ Yo'q, qaytadan"


def registration_start_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=REGISTRATION_START_BUTTON, callback_data="registration:start")
    builder.adjust(1)
    return builder.as_markup()


def channels_kb(channels: list[dict[str, str | int | None]]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for channel in channels:
        join_url = channel.get("invite_link") or channel.get("join_url")
        title = str(channel.get("title") or channel.get("chat_id"))
        if join_url:
            builder.button(text=title, url=str(join_url))
    builder.button(text=CHECK_CHANNELS_BUTTON, callback_data="registration:check_channels")
    builder.adjust(1)
    return builder.as_markup()


def phone_kb() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.add(KeyboardButton(text=PHONE_BUTTON, request_contact=True))
    builder.adjust(1)
    return builder.as_markup(resize_keyboard=True, one_time_keyboard=True)


def confirmation_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=CONFIRM_BUTTON, callback_data="registration:confirm_yes")
    builder.button(text=RESTART_BUTTON, callback_data="registration:confirm_no")
    builder.adjust(2)
    return builder.as_markup()


def remove_kb() -> ReplyKeyboardRemove:
    return ReplyKeyboardRemove()
