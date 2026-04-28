from __future__ import annotations

from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

LEADS_BUTTON = "Leads"
NOOP_CALLBACK = "admin_noop"


def admin_panel_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="👥 Ishtirokchilar ro'yxati", callback_data="admin_participants")
    builder.button(text="📢 Kanallarni boshqarish", callback_data="admin_channels")
    builder.button(text="📣 Xabar yuborish", callback_data="admin_broadcast")
    builder.button(text="📊 Lead panel", callback_data="admin_leads")
    builder.button(text="📊 Statistika", callback_data="admin_stats")
    builder.button(text="📥 Excel eksport", callback_data="admin_export")
    builder.adjust(1)
    return builder.as_markup()


def channels_admin_kb(channels: list[dict[str, str | int | None]]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for channel in channels:
        builder.button(
            text=f"🗑 {channel['title']}",
            callback_data=f"admin_del_channel_{channel['id']}",
        )
    builder.button(text="➕ Yangi kanal qo'shish", callback_data="admin_add_channel")
    builder.button(text="🔙 Orqaga", callback_data="admin_back_panel")
    builder.adjust(1)
    return builder.as_markup()


def participants_list_kb(*, page: int, total_pages: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    prev_page = page - 1 if page > 1 else 1
    next_page = page + 1 if page < total_pages else total_pages
    builder.button(
        text="⬅️",
        callback_data=f"admin_participants:{prev_page}" if page > 1 else NOOP_CALLBACK,
    )
    builder.button(
        text="➡️",
        callback_data=f"admin_participants:{next_page}" if page < total_pages else NOOP_CALLBACK,
    )
    builder.button(text="🔍 Qidirish", callback_data="admin_search_user")
    builder.button(text="🔙 Orqaga", callback_data="admin_back_panel")
    builder.adjust(2, 1, 1)
    return builder.as_markup()


def participant_search_results_kb(results: list[dict[str, str | int | None]]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for participant in results:
        builder.button(text="👤 Ko'rish", callback_data=f"admin_view_participant_{participant['id']}")
    builder.button(text="🔙 Orqaga", callback_data="admin_participants")
    builder.adjust(1)
    return builder.as_markup()


def participant_profile_kb(*, participant_id: int, chat_url: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="💬 Xabar yozish", url=chat_url)
    builder.button(text="✏️ Holat o'zgartirish", callback_data=f"admin_status_menu_{participant_id}")
    builder.button(text="📝 Izoh qo'shish", callback_data=f"admin_note_{participant_id}")
    builder.button(text="🔙 Orqaga", callback_data="admin_participants")
    builder.adjust(1)
    return builder.as_markup()


def participant_status_kb(participant_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="🆕 Yangi", callback_data=f"admin_set_status_{participant_id}_new")
    builder.button(text="💬 Bog'lanildi", callback_data=f"admin_set_status_{participant_id}_contacted")
    builder.button(text="✅ Tasdiqlandi", callback_data=f"admin_set_status_{participant_id}_confirmed")
    builder.button(text="❌ Rad etildi", callback_data=f"admin_set_status_{participant_id}_rejected")
    builder.button(text="🔙 Orqaga", callback_data=f"admin_view_participant_{participant_id}")
    builder.adjust(1)
    return builder.as_markup()


def stats_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="🔙 Orqaga", callback_data="admin_back_panel")
    builder.adjust(1)
    return builder.as_markup()


def broadcast_confirm_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Ha, yubor", callback_data="admin_broadcast_yes")
    builder.button(text="❌ Bekor qilish", callback_data="admin_broadcast_cancel")
    builder.adjust(1)
    return builder.as_markup()


def leads_actions_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="🆕 Yangi (0)", callback_data="leads_filter_new")
    builder.button(text="💬 Bog'lanildi (0)", callback_data="leads_filter_contacted")
    builder.button(text="✅ Tasdiqlandi (0)", callback_data="leads_filter_confirmed")
    builder.button(text="❌ Rad etildi (0)", callback_data="leads_filter_rejected")
    builder.button(text="👥 Barchasi", callback_data="leads_filter_all")
    builder.button(text="🔙 Orqaga", callback_data="admin_back_panel")
    builder.adjust(1)
    return builder.as_markup()


def leads_dashboard_kb(counts: dict[str, int]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=f"🆕 Yangi ({counts['new']})", callback_data="leads_filter_new")
    builder.button(text=f"💬 Bog'lanildi ({counts['contacted']})", callback_data="leads_filter_contacted")
    builder.button(text=f"✅ Tasdiqlandi ({counts['confirmed']})", callback_data="leads_filter_confirmed")
    builder.button(text=f"❌ Rad etildi ({counts['rejected']})", callback_data="leads_filter_rejected")
    builder.button(text="👥 Barchasi", callback_data="leads_filter_all")
    builder.button(text="🔙 Orqaga", callback_data="admin_back_panel")
    builder.adjust(1)
    return builder.as_markup()


def leads_list_kb(
    leads: list[dict[str, str | int | None]],
    *,
    status: str,
    page: int,
    total_pages: int,
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    start_number = (page - 1) * 8 + 1
    for index, lead in enumerate(leads, start=start_number):
        builder.button(text=f"👤 {index}", callback_data=f"lead_view_{lead['id']}")

    prev_page = page - 1 if page > 1 else 1
    next_page = page + 1 if page < total_pages else total_pages
    builder.button(
        text="⬅️",
        callback_data=f"leads_filter_{status}:{prev_page}" if page > 1 else NOOP_CALLBACK,
    )
    builder.button(
        text="➡️",
        callback_data=f"leads_filter_{status}:{next_page}" if page < total_pages else NOOP_CALLBACK,
    )
    builder.button(text="🔙 Orqaga", callback_data="admin_leads")
    if leads:
        builder.adjust(*([1] * len(leads)), 2, 1)
    else:
        builder.adjust(2, 1)
    return builder.as_markup()


def lead_detail_kb(lead: dict[str, str | int | None]) -> InlineKeyboardMarkup:
    current_status = str(lead["status"])
    status_buttons = [
        ("new", "🆕 Yangi qil"),
        ("contacted", "💬 Bog'lanildi"),
        ("confirmed", "✅ Tasdiqla"),
        ("rejected", "❌ Rad et"),
    ]

    builder = InlineKeyboardBuilder()
    visible_statuses = [item for item in status_buttons if item[0] != current_status]
    for status, label in visible_statuses:
        builder.button(text=label, callback_data=f"lead_status_{lead['id']}_{status}")

    builder.button(
        text="📝 Izoh qo'shish/tahrirlash",
        callback_data=f"lead_note_{lead['id']}",
    )
    builder.button(
        text="✉️ Telegram'da yoz",
        url=f"tg://user?id={lead['telegram_id']}",
    )
    back_callback = "admin_leads"
    if lead.get("list_status"):
        back_callback = f"leads_filter_{lead['list_status']}:{lead.get('list_page', 1)}"
    builder.button(text="🔙 Orqaga", callback_data=back_callback)

    adjust_pattern: list[int] = []
    if visible_statuses:
        adjust_pattern.append(len(visible_statuses))
    adjust_pattern.extend([2, 1])
    builder.adjust(*adjust_pattern)
    return builder.as_markup()
