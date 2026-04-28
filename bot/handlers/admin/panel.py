from __future__ import annotations

import hmac
from datetime import datetime

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.config import Config
from bot.filters import IsAdmin, IsSuperAdmin, PrivateChatFilter
from bot.keyboards.admin_kb import NOOP_CALLBACK, admin_panel_kb, stats_kb
from bot.states import AdminAuthStates
from bot.utils.db import Database
from bot.utils.sanitize import sanitize_text

router = Router(name="admin_panel")
router.message.filter(PrivateChatFilter())
router.callback_query.filter(IsAdmin())


def _format_datetime(value: datetime | None) -> str:
    if value is None:
        return "Hozircha yo'q"
    return value.strftime("%d.%m.%Y %H:%M")


def _panel_text(stats: dict[str, object]) -> str:
    lead_counts = stats["lead_counts"]
    return (
        "🛡 Admin Panel — Robotnic\n\n"
        "📊 Joriy statistika:\n"
        f"   👥 Jami ro'yxatdan o'tganlar: {stats['count']} kishi\n"
        f"   📢 Faol kanallar: {stats['channel_count']} ta\n"
        f"   📅 So'nggi ro'yxat: {_format_datetime(stats['last_registration'])}\n"
        f"   🆕 Yangi leadlar: {lead_counts['new']} ta\n"
        f"   💬 Bog'lanildi: {lead_counts['contacted']} ta\n"
        f"   ✅ Tasdiqlandi: {lead_counts['confirmed']} ta\n"
        f"   ❌ Rad etildi: {lead_counts['rejected']} ta\n\n"
        "Kerakli bo'limni tanlang:"
    )


def _stats_text(stats: dict[str, object]) -> str:
    lead_counts = stats["lead_counts"]
    total = max(int(stats["total"]), 1)

    def pct(value: int) -> str:
        percent = (value * 100) / total if total else 0
        return f"{percent:.1f}".rstrip("0").rstrip(".")

    return (
        "📊 Batafsil statistika\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"👥 Ro'yxatdan o'tganlar: {stats['total']}\n\n"
        "📈 Lead holatlari:\n"
        f"   🆕 Yangi:       {lead_counts['new']} ({pct(lead_counts['new'])}%)\n"
        f"   💬 Bog'lanildi: {lead_counts['contacted']} ({pct(lead_counts['contacted'])}%)\n"
        f"   ✅ Tasdiqlandi: {lead_counts['confirmed']} ({pct(lead_counts['confirmed'])}%)\n"
        f"   ❌ Rad etildi:  {lead_counts['rejected']} ({pct(lead_counts['rejected'])}%)\n\n"
        f"📅 Bugungi yangilar: {stats['today_count']}\n"
        f"📢 Faol kanallar: {stats['channel_count']} ta\n"
        "━━━━━━━━━━━━━━━━━━━━"
    )


async def _show_panel(target: Message | CallbackQuery, db: Database) -> None:
    stats = await db.get_panel_overview()
    text = _panel_text(stats)
    if isinstance(target, CallbackQuery):
        await target.message.edit_text(text, reply_markup=admin_panel_kb())
    else:
        await target.answer(text, reply_markup=admin_panel_kb())


@router.message(Command("admin"))
async def admin_panel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(AdminAuthStates.waiting_password)
    await message.answer(
        "🔐 Admin kirish\n\n"
        "Admin parolini kiriting.\n\n"
        "Bekor qilish uchun /cancel yuboring."
    )


@router.message(AdminAuthStates.waiting_password, Command("cancel"))
async def cancel_admin_auth(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("❌ Bekor qilindi.")


@router.message(AdminAuthStates.waiting_password)
async def process_admin_password(
    message: Message,
    db: Database,
    state: FSMContext,
    config: Config,
) -> None:
    submitted_password = sanitize_text(message.text, max_length=128)
    if not submitted_password:
        await message.answer(
            "🔐 Admin kirish\n\n"
            "Admin parolini kiriting.\n\n"
            "Bekor qilish uchun /cancel yuboring."
        )
        return

    if not hmac.compare_digest(submitted_password, config.admin_password):
        await message.answer(
            "❌ Noto'g'ri parol.\n\n"
            "Qayta urinib ko'ring yoki /cancel yuboring."
        )
        return

    await db.upsert_user(message.from_user)
    await db.add_admin(message.from_user.id, added_by=message.from_user.id)
    await state.clear()
    await message.answer("✅ Admin kirish muvaffaqiyatli bajarildi.")
    await _show_panel(message, db)


@router.callback_query(F.data == "admin_back_panel")
async def admin_back_panel(callback: CallbackQuery, db: Database, state: FSMContext) -> None:
    await state.clear()
    await callback.answer()
    await _show_panel(callback, db)


@router.callback_query(F.data == "admin_stats")
async def admin_stats(callback: CallbackQuery, db: Database) -> None:
    stats = await db.get_detailed_statistics()
    await callback.answer()
    await callback.message.edit_text(_stats_text(stats), reply_markup=stats_kb())

@router.message(IsSuperAdmin(), Command("addadmin"))
async def add_admin_command(message: Message, db: Database) -> None:
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) != 2 or not parts[1].strip().lstrip("-").isdigit():
        await message.answer("Foydalanish: /addadmin {telegram_id}")
        return
    telegram_id = int(parts[1].strip())
    await db.add_admin(telegram_id, added_by=message.from_user.id)
    await message.answer(f"✅ Admin qo'shildi: {telegram_id}")


@router.message(IsSuperAdmin(), Command("removeadmin"))
async def remove_admin_command(message: Message, db: Database, config: Config) -> None:
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) != 2 or not parts[1].strip().lstrip("-").isdigit():
        await message.answer("Foydalanish: /removeadmin {telegram_id}")
        return
    telegram_id = int(parts[1].strip())
    if telegram_id in config.superadmin_ids:
        await message.answer("❌ Superadminni o'chirib bo'lmaydi.")
        return
    removed = await db.remove_admin(telegram_id)
    if not removed:
        await message.answer("❌ Admin topilmadi.")
        return
    await message.answer(f"✅ Admin o'chirildi: {telegram_id}")


@router.message(IsAdmin(), Command("admins"))
async def list_admins_command(message: Message, db: Database) -> None:
    admins = await db.list_admins()
    if not admins:
        await message.answer("Adminlar ro'yxati bo'sh.")
        return
    lines = ["👮 Adminlar ro'yxati", ""]
    for index, admin in enumerate(admins, start=1):
        name = admin.get("first_name") or "Noma'lum"
        last_name = admin.get("last_name") or ""
        username = f"@{admin['username']}" if admin.get("username") else "-"
        role = "Superadmin" if admin["is_superadmin"] else "Admin"
        lines.append(
            f"{index}. {name} {last_name}".strip()
            + f"\n   ID: {admin['telegram_id']}\n   Username: {username}\n   Rol: {role}"
        )
    await message.answer("\n".join(lines))


@router.callback_query(F.data == NOOP_CALLBACK)
async def noop_callback(callback: CallbackQuery) -> None:
    await callback.answer()
