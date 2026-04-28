from __future__ import annotations

from datetime import datetime

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import BufferedInputFile, CallbackQuery, Message

from bot.filters import IsAdmin, PrivateChatFilter
from bot.keyboards.admin_kb import (
    participant_profile_kb,
    participant_search_results_kb,
    participant_status_kb,
    participants_list_kb,
)
from bot.states import AdminParticipantStates
from bot.utils.db import Database
from bot.utils.export import generate_excel_report
from bot.utils.sanitize import sanitize_text

router = Router(name="admin_participants")
router.message.filter(IsAdmin(), PrivateChatFilter())
router.callback_query.filter(IsAdmin())

STATUS_EMOJI = {
    "new": "🆕",
    "contacted": "💬",
    "confirmed": "✅",
    "rejected": "❌",
}

STATUS_UZ = {
    "new": "Yangi",
    "contacted": "Bog'lanildi",
    "confirmed": "Tasdiqlandi",
    "rejected": "Rad etildi",
}

VALID_STATUSES = set(STATUS_EMOJI)


def _format_datetime(value: datetime | None) -> str:
    if value is None:
        return "Noma'lum"
    return value.strftime("%d.%m.%Y %H:%M")


def _participants_text(
    participants: list[dict[str, str | int | None]],
    *,
    page: int,
    total_pages: int,
    total: int,
) -> str:
    if participants:
        start_index = (page - 1) * 10 + 1
        lines = [
            f"{start_index + index}. {participant['first_name']} {participant['last_name']} — "
            f"{participant['phone']} — {STATUS_EMOJI.get(str(participant['status']), '🆕')}"
            for index, participant in enumerate(participants)
        ]
        body = "\n".join(lines)
    else:
        body = "Hozircha ishtirokchilar yo'q."

    return (
        "👥 Ishtirokchilar ro'yxati\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"{body}\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"📄 Sahifa: {page} / {total_pages} (jami {total} ta)"
    )


def _participant_chat_url(participant: dict[str, str | int | None]) -> str:
    username = participant.get("username")
    if username:
        return f"https://t.me/{username}"
    return f"tg://user?id={participant['telegram_id']}"


def _participant_profile_text(participant: dict[str, str | int | None]) -> str:
    status = str(participant["status"])
    username = f"@{participant['username']}" if participant.get("username") else "mavjud emas"
    return (
        "👤 Ishtirokchi profili\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"Ism: {participant['first_name']} {participant['last_name']}\n"
        f"Telegram: {username}\n"
        f"Telefon: {participant['phone']}\n"
        f"Holat: {STATUS_EMOJI.get(status, '🆕')} {STATUS_UZ.get(status, 'Yangi')}\n"
        f"Qo'shildi: {_format_datetime(participant.get('created_at'))}\n"
        "━━━━━━━━━━━━━━━━━━━━"
    )


@router.callback_query(F.data == "admin_participants")
@router.callback_query(F.data.startswith("admin_participants:"))
async def view_participants(callback: CallbackQuery, db: Database, state: FSMContext) -> None:
    await state.clear()
    page = 1
    if callback.data != "admin_participants":
        page = int(callback.data.split(":", maxsplit=1)[1])

    participants, total, total_pages = await db.get_participants_page(page=page, per_page=10)
    current_page = min(max(page, 1), total_pages)
    await callback.answer()
    await callback.message.edit_text(
        _participants_text(participants, page=current_page, total_pages=total_pages, total=total),
        reply_markup=participants_list_kb(page=current_page, total_pages=total_pages),
    )


@router.callback_query(F.data == "admin_search_user")
async def admin_search_user(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(AdminParticipantStates.searching_user)
    await callback.answer()
    await callback.message.answer("🔍 Qidirish\n\nIsm, familiya yoki telefon raqam kiriting:")


@router.message(AdminParticipantStates.searching_user)
async def process_search(message: Message, state: FSMContext, db: Database) -> None:
    query = sanitize_text(message.text, max_length=128)
    if not query:
        await message.answer("🔍 Qidirish\n\nIsm, familiya yoki telefon raqam kiriting:")
        return

    results = await db.search_participants(query)
    await state.clear()
    if not results:
        await message.answer("Mos ishtirokchi topilmadi.")
        return

    lines = [
        f"{index}. {row['first_name']} {row['last_name']} — {row['phone']}"
        for index, row in enumerate(results, start=1)
    ]
    await message.answer(
        "🔍 Qidiruv natijalari\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"{chr(10).join(lines)}\n"
        "━━━━━━━━━━━━━━━━━━━━",
        reply_markup=participant_search_results_kb(results),
    )


@router.callback_query(F.data.startswith("admin_view_participant_"))
async def view_participant(callback: CallbackQuery, db: Database) -> None:
    participant_id = int(callback.data.removeprefix("admin_view_participant_"))
    participant = await db.get_participant(participant_id)
    if not participant:
        await callback.answer("Ishtirokchi topilmadi.", show_alert=True)
        return

    await callback.answer()
    await callback.message.edit_text(
        _participant_profile_text(participant),
        reply_markup=participant_profile_kb(
            participant_id=participant_id,
            chat_url=_participant_chat_url(participant),
        ),
    )


@router.callback_query(F.data.startswith("admin_status_menu_"))
async def status_menu(callback: CallbackQuery, db: Database) -> None:
    participant_id = int(callback.data.removeprefix("admin_status_menu_"))
    participant = await db.get_participant(participant_id)
    if not participant:
        await callback.answer("Ishtirokchi topilmadi.", show_alert=True)
        return

    await callback.answer()
    await callback.message.edit_text(
        "✏️ Holat o'zgartirish\n\nYangi holatni tanlang:",
        reply_markup=participant_status_kb(participant_id),
    )


@router.callback_query(F.data.startswith("admin_set_status_"))
async def set_status(callback: CallbackQuery, db: Database) -> None:
    payload = callback.data.removeprefix("admin_set_status_")
    participant_id_raw, status = payload.rsplit("_", maxsplit=1)
    participant_id = int(participant_id_raw)
    if status not in VALID_STATUSES:
        await callback.answer("Noto'g'ri holat.", show_alert=True)
        return

    await db.update_participant_status(participant_id, status)
    participant = await db.get_participant(participant_id)
    if not participant:
        await callback.answer("Ishtirokchi topilmadi.", show_alert=True)
        return

    await callback.answer("✅ Holat yangilandi")
    await callback.message.edit_text(
        _participant_profile_text(participant),
        reply_markup=participant_profile_kb(
            participant_id=participant_id,
            chat_url=_participant_chat_url(participant),
        ),
    )


@router.callback_query(F.data.startswith("admin_note_"))
async def add_note_prompt(callback: CallbackQuery, state: FSMContext, db: Database) -> None:
    participant_id = int(callback.data.removeprefix("admin_note_"))
    participant = await db.get_participant(participant_id)
    if not participant:
        await callback.answer("Ishtirokchi topilmadi.", show_alert=True)
        return

    await state.clear()
    await state.set_state(AdminParticipantStates.waiting_note)
    await state.update_data(participant_id=participant_id)
    await callback.answer()
    await callback.message.answer("📝 Izoh qo'shish\n\nIzoh matnini yuboring:")


@router.message(AdminParticipantStates.waiting_note)
async def save_note(message: Message, state: FSMContext, db: Database) -> None:
    note = sanitize_text(message.text, max_length=500)
    if not note:
        await message.answer("📝 Izoh qo'shish\n\nIzoh matnini yuboring:")
        return

    data = await state.get_data()
    participant_id = int(data["participant_id"])
    await db.append_participant_note(
        participant_id=participant_id,
        note=note,
        admin_telegram_id=message.from_user.id,
    )
    participant = await db.get_participant(participant_id)
    await state.clear()
    if not participant:
        await message.answer("Ishtirokchi topilmadi.")
        return

    await message.answer("✅ Izoh saqlandi.")
    await message.answer(
        _participant_profile_text(participant),
        reply_markup=participant_profile_kb(
            participant_id=participant_id,
            chat_url=_participant_chat_url(participant),
        ),
    )


@router.callback_query(F.data == "admin_export")
async def export_participants(callback: CallbackQuery, db: Database) -> None:
    participants = await db.list_participants(limit=None)
    report = await generate_excel_report(participants)
    count = len(participants)
    date_string = datetime.now().strftime("%d.%m.%Y %H:%M")
    filename_date = datetime.now().strftime("%Y-%m-%d")
    await callback.answer("📥 Eksport tayyorlanmoqda...")
    await callback.message.answer_document(
        BufferedInputFile(report.getvalue(), filename=f"Robotnic_{filename_date}.xlsx"),
        caption=(
            "📥 Ishtirokchilar ro'yxati\n\n"
            f"📊 Jami: {count} ta\n"
            f"📅 {date_string}"
        ),
    )
