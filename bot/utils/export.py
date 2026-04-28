from __future__ import annotations

import csv
import io
from datetime import datetime
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

STATUS_UZ = {
    "new": "Yangi",
    "contacted": "Bog'lanildi",
    "confirmed": "Tasdiqlandi",
    "rejected": "Rad etildi",
}

HEADER_FILL = PatternFill(fill_type="solid", fgColor="1F4E79")
HEADER_FONT = Font(color="FFFFFF", bold=True)
ALT_FILL = PatternFill(fill_type="solid", fgColor="EBF3FB")
WHITE_FILL = PatternFill(fill_type="solid", fgColor="FFFFFF")


def _render_csv(fieldnames: list[str], rows: list[dict[str, Any]]) -> bytes:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=fieldnames)
    writer.writeheader()
    for row in rows:
        writer.writerow({field: row.get(field) for field in fieldnames})
    return buffer.getvalue().encode("utf-8")


async def generate_excel_report(participants: list[dict[str, Any]]) -> io.BytesIO:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Ishtirokchilar"

    headers = ["№", "Ism", "Familiya", "Telegram", "Telefon", "Holat", "Sana"]
    sheet.append(headers)
    for cell in sheet[1]:
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL

    counts = {"new": 0, "contacted": 0, "confirmed": 0, "rejected": 0}
    for index, participant in enumerate(participants, start=1):
        status = str(participant.get("status") or "new")
        if status in counts:
            counts[status] += 1
        username = participant.get("username")
        telegram = f"@{username}" if username else f"tg://user?id={participant['telegram_id']}"
        created_at = participant.get("created_at")
        formatted_date = created_at.strftime("%d.%m.%Y %H:%M") if isinstance(created_at, datetime) else str(created_at or "")
        row = [
            index,
            participant.get("first_name", ""),
            participant.get("last_name", ""),
            telegram,
            participant.get("phone", ""),
            STATUS_UZ.get(status, "Yangi"),
            formatted_date,
        ]
        sheet.append(row)
        fill = ALT_FILL if index % 2 == 1 else WHITE_FILL
        for cell in sheet[sheet.max_row]:
            cell.fill = fill

    sheet.auto_filter.ref = f"A1:G{max(sheet.max_row, 1)}"
    sheet.freeze_panes = "A2"

    for column in sheet.columns:
        max_length = 0
        column_letter = column[0].column_letter
        for cell in column:
            value = "" if cell.value is None else str(cell.value)
            max_length = max(max_length, len(value))
        sheet.column_dimensions[column_letter].width = min(max_length + 2, 40)

    stats_sheet = workbook.create_sheet("Statistika")
    summary_rows = [
        ["Jami ro'yxatdan o'tganlar", len(participants)],
        ["Yangi", counts["new"]],
        ["Bog'lanildi", counts["contacted"]],
        ["Tasdiqlandi", counts["confirmed"]],
        ["Rad etildi", counts["rejected"]],
        ["Eksport sanasi", datetime.now().strftime("%d.%m.%Y %H:%M")],
    ]
    for row in summary_rows:
        stats_sheet.append(row)
    for row_index in range(1, len(summary_rows) + 1):
        stats_sheet[f"A{row_index}"].font = Font(bold=True)
    stats_sheet.column_dimensions["A"].width = 28
    stats_sheet.column_dimensions["B"].width = 20

    buffer = io.BytesIO()
    workbook.save(buffer)
    buffer.seek(0)
    return buffer


def build_participants_csv(rows: list[dict[str, Any]]) -> bytes:
    return _render_csv(
        [
            "full_name",
            "phone",
            "status",
            "created_at",
            "telegram_id",
            "username",
        ],
        rows,
    )


def build_leads_csv(rows: list[dict[str, Any]]) -> bytes:
    return _render_csv(
        [
            "full_name",
            "phone",
            "source",
            "created_at",
            "telegram_id",
            "username",
            "first_name",
            "last_name",
        ],
        rows,
    )
