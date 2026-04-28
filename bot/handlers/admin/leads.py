from __future__ import annotations

import math
from datetime import datetime

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.filters import IsAdmin, PrivateChatFilter
from bot.keyboards.admin_kb import lead_detail_kb, leads_dashboard_kb, leads_list_kb
from bot.states import AdminLeadStates
from bot.utils.db import Database
from bot.utils.sanitize import sanitize_text

router = Router(name="admin_leads")
router.message.filter(IsAdmin(), PrivateChatFilter())
router.callback_query.filter(IsAdmin())

STATUS_EMOJI = {
    "new": "🆕",
    "contacted": "💬",
    "confirmed": "✅",
    "rejected": "❌",
    "all": "👥",
}

STATUS_UZ = {
    "new": "Yangi",
    "contacted": "Bog'lanildi",
    "confirmed": "Tasdiqlandi",
    "rejected": "Rad etildi",
    "all": "Barchasi",
}

VALID_STATUSES = {"new", "contacted", "confirmed", "rejected"}
PAGE_SIZE = 8


def _format_datetime(value: datetime | None) -> str:
    if value is None:
        return "Noma'lum"
    return value.strftime("%d.%m.%Y %H:%M")


def _dashboard_text(counts: dict[str, int]) -> str:
    total = sum(counts.values())
    return (
        "📊 Lead boshqaruv paneli\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"🆕 Yangi:        {counts['new']} ta\n"
        f"💬 Bog'lanildi:  {counts['contacted']} ta\n"
        f"✅ Tasdiqlandi:  {counts['confirmed']} ta\n"
        f"❌ Rad etildi:   {counts['rejected']} ta\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"📈 Jami: {total} ta\n\n"
        "Qaysi toifani ko'rish kerak?"
    )


def _build_list_text(
    leads: list[dict[str, str | int | None]],
    *,
    status: str,
    page: int,
    total_pages: int,
) -> str:
    if leads:
        start = (page - 1) * PAGE_SIZE + 1
        rows: list[str] = []
        for index, lead in enumerate(leads, start=start):
            rows.append(
                f"{index}. {lead['first_name']} {lead['last_name']} | {lead['phone']}\n"
                f"   📅 {_format_datetime(lead.get('created_at'))}"
            )
        body = "\n".join(rows)
    else:
        body = "Leadlar topilmadi."

    return (
        f"{STATUS_EMOJI[status]} {STATUS_UZ[status]} — ro'yxat\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"{body}\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"📄 Sahifa: {page}/{total_pages}"
    )


def _lead_detail_text(lead: dict[str, str | int | None]) -> str:
    username_part = f"@{lead['username']}" if lead.get("username") else "mavjud emas"
    lines = [
        "👤 Lead profili",
        "━━━━━━━━━━━━━━━━━━━━",
        f"Ism:      {lead['first_name']} {lead['last_name']}",
        f"Telegram: {username_part} (tg://user?id={lead['telegram_id']})",
        f"Telefon:  {lead['phone']}",
        f"Holat:    {STATUS_EMOJI[str(lead['status'])]} {STATUS_UZ[str(lead['status'])]}",
        f"Qo'shildi: {_format_datetime(lead.get('created_at'))}",
    ]
    if lead.get("admin_note"):
        lines.append(f"📝 Izoh:   {lead['admin_note']}")
    if lead.get("contacted_at"):
        lines.append(f"📞 Bog'lanildi: {_format_datetime(lead.get('contacted_at'))}")
    lines.append("━━━━━━━━━━━━━━━━━━━━")
    return "\n".join(lines)


def _paginate(items: list[dict[str, str | int | None]], page: int) -> tuple[list[dict[str, str | int | None]], int, int]:
    total_pages = max(1, math.ceil(len(items) / PAGE_SIZE)) if items else 1
    page = min(max(page, 1), total_pages)
    start = (page - 1) * PAGE_SIZE
    end = start + PAGE_SIZE
    return items[start:end], page, total_pages


async def _show_dashboard(target: Message | CallbackQuery, db: Database) -> None:
    counts = await db.get_lead_counts_by_status()
    text = _dashboard_text(counts)
    keyboard = leads_dashboard_kb(counts)
    if isinstance(target, CallbackQuery):
        await target.message.edit_text(text, reply_markup=keyboard)
    else:
        await target.answer(text, reply_markup=keyboard)


@router.message(Command("leads"))
async def leads_command(message: Message, db: Database, state: FSMContext) -> None:
    await state.clear()
    await _show_dashboard(message, db)


@router.message(Command("cancel"))
async def cancel_admin_state(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("❌ Bekor qilindi.")


@router.callback_query(F.data == "admin_leads")
async def admin_leads(callback: CallbackQuery, db: Database, state: FSMContext) -> None:
    await state.clear()
    await callback.answer()
    await _show_dashboard(callback, db)


@router.callback_query(F.data.startswith("leads_filter_"))
async def filter_leads(callback: CallbackQuery, db: Database, state: FSMContext) -> None:
    payload = callback.data.removeprefix("leads_filter_")
    if ":" in payload:
        status, page_raw = payload.split(":", maxsplit=1)
        page = int(page_raw)
    else:
        status = payload
        page = 1

    if status not in VALID_STATUSES | {"all"}:
        await callback.answer("Noto'g'ri filter.", show_alert=True)
        return

    leads = await db.get_leads_by_status(None if status == "all" else status)
    page_items, current_page, total_pages = _paginate(leads, page)
    current_data = await state.get_data()
    await state.clear()
    await state.update_data(
        lead_list_status=status,
        lead_list_page=current_page,
        participant_id=current_data.get("participant_id"),
    )
    await callback.answer()
    await callback.message.edit_text(
        _build_list_text(page_items, status=status, page=current_page, total_pages=total_pages),
        reply_markup=leads_list_kb(
            page_items,
            status=status,
            page=current_page,
            total_pages=total_pages,
        ),
    )


@router.callback_query(F.data.startswith("lead_view_"))
async def lead_view(callback: CallbackQuery, db: Database, state: FSMContext) -> None:
    participant_id = int(callback.data.removeprefix("lead_view_"))
    lead = await db.get_lead_by_id(participant_id)
    if not lead:
        await callback.answer("Lead topilmadi.", show_alert=True)
        return

    state_data = await state.get_data()
    lead["list_status"] = state_data.get("lead_list_status", "all")
    lead["list_page"] = state_data.get("lead_list_page", 1)
    await callback.answer()
    await callback.message.edit_text(_lead_detail_text(lead), reply_markup=lead_detail_kb(lead))


@router.callback_query(F.data.startswith("lead_status_"))
async def change_lead_status(callback: CallbackQuery, db: Database, bot: Bot, state: FSMContext) -> None:
    payload = callback.data.removeprefix("lead_status_")
    participant_id_raw, new_status = payload.rsplit("_", maxsplit=1)
    participant_id = int(participant_id_raw)
    if new_status not in VALID_STATUSES:
        await callback.answer("Noto'g'ri holat.", show_alert=True)
        return

    old_status, lead = await db.update_lead_status(participant_id, new_status, callback.from_user.id)
    if not lead:
        await callback.answer("Lead topilmadi.", show_alert=True)
        return

    state_data = await state.get_data()
    lead["list_status"] = state_data.get("lead_list_status", "all")
    lead["list_page"] = state_data.get("lead_list_page", 1)
    if new_status == "confirmed":
        try:
            await bot.send_message(
                lead["telegram_id"],
                "🎉 Robotnic\n\n"
                "Sizning ishtirokingiz tasdiqlandi!\n"
                "Turnir kuni haqida xabar beramiz. Omad! 🚀",
            )
        except Exception:
            pass

    await callback.answer(
        f"✅ Holat o'zgartirildi: {STATUS_EMOJI.get(old_status, '🆕')} → {STATUS_EMOJI[new_status]}"
    )
    await callback.message.edit_text(_lead_detail_text(lead), reply_markup=lead_detail_kb(lead))


@router.callback_query(F.data.startswith("lead_note_"))
async def lead_note_prompt(callback: CallbackQuery, state: FSMContext, db: Database) -> None:
    participant_id = int(callback.data.removeprefix("lead_note_"))
    lead = await db.get_lead_by_id(participant_id)
    if not lead:
        await callback.answer("Lead topilmadi.", show_alert=True)
        return

    current_data = await state.get_data()
    await state.clear()
    await state.set_state(AdminLeadStates.waiting_note)
    await state.update_data(
        participant_id=participant_id,
        lead_list_status=current_data.get("lead_list_status", "all"),
        lead_list_page=current_data.get("lead_list_page", 1),
    )
    await callback.answer()
    await callback.message.answer(
        "📝 Izoh kiriting:\n\n"
        "(Mavjud izoh bo'lsa, yangi matn uni almashtiradi)\n\n"
        "Bekor qilish uchun /cancel yuboring."
    )


@router.message(AdminLeadStates.waiting_note)
async def process_lead_note(message: Message, state: FSMContext, db: Database) -> None:
    text = sanitize_text(message.text, max_length=500)
    if not text:
        await message.answer(
            "📝 Izoh kiriting:\n\n"
            "(Mavjud izoh bo'lsa, yangi matn uni almashtiradi)\n\n"
            "Bekor qilish uchun /cancel yuboring."
        )
        return

    data = await state.get_data()
    participant_id = int(data["participant_id"])
    lead = await db.update_lead_note(participant_id, text)
    await state.clear()
    if not lead:
        await message.answer("Lead topilmadi.")
        return

    lead["list_status"] = data.get("lead_list_status", "all")
    lead["list_page"] = data.get("lead_list_page", 1)
    await message.answer("✅ Izoh saqlandi!")
    await message.answer(_lead_detail_text(lead), reply_markup=lead_detail_kb(lead))
