from __future__ import annotations

import asyncio
import math
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from aiogram.types import User


DATETIME_FIELDS = {
    "created_at",
    "updated_at",
    "contacted_at",
    "last_registration",
}


class Database:
    def __init__(self, path: str) -> None:
        self.path = path
        self._conn: sqlite3.Connection | None = None
        self._lock = asyncio.Lock()

    async def connect(self) -> None:
        if self._conn is not None:
            return
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        await self._execute("PRAGMA foreign_keys = ON;", commit=False)
        await self._execute("PRAGMA journal_mode = WAL;", commit=False)

    async def close(self) -> None:
        if self._conn is None:
            return
        conn = self._conn
        self._conn = None
        await asyncio.to_thread(conn.close)

    @property
    def conn(self) -> sqlite3.Connection:
        if self._conn is None:
            raise RuntimeError("Database connection is not initialized")
        return self._conn

    def _normalize_value(self, key: str, value: Any) -> Any:
        if value is None:
            return None
        if key in DATETIME_FIELDS and isinstance(value, str):
            try:
                return datetime.fromisoformat(value)
            except ValueError:
                return value
        return value

    def _row_to_dict(self, row: sqlite3.Row | None) -> dict[str, Any] | None:
        if row is None:
            return None
        data = dict(row)
        return {key: self._normalize_value(key, value) for key, value in data.items()}

    async def _execute(
        self,
        query: str,
        params: tuple[Any, ...] = (),
        *,
        commit: bool = True,
    ) -> None:
        async with self._lock:
            await asyncio.to_thread(self._execute_sync, query, params, commit)

    def _execute_sync(self, query: str, params: tuple[Any, ...], commit: bool) -> None:
        cursor = self.conn.execute(query, params)
        cursor.close()
        if commit:
            self.conn.commit()

    async def _fetchone(self, query: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
        async with self._lock:
            row = await asyncio.to_thread(self._fetchone_sync, query, params)
        return self._row_to_dict(row)

    def _fetchone_sync(self, query: str, params: tuple[Any, ...]) -> sqlite3.Row | None:
        cursor = self.conn.execute(query, params)
        row = cursor.fetchone()
        cursor.close()
        return row

    async def _fetchall(self, query: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        async with self._lock:
            rows = await asyncio.to_thread(self._fetchall_sync, query, params)
        return [self._row_to_dict(row) for row in rows if row is not None]

    def _fetchall_sync(self, query: str, params: tuple[Any, ...]) -> list[sqlite3.Row]:
        cursor = self.conn.execute(query, params)
        rows = cursor.fetchall()
        cursor.close()
        return rows

    async def _fetchval(self, query: str, params: tuple[Any, ...] = ()) -> Any:
        row = await self._fetchone(query, params)
        if not row:
            return None
        return next(iter(row.values()))

    async def _transaction(self, fn: Callable[[sqlite3.Connection], Any]) -> Any:
        async with self._lock:
            return await asyncio.to_thread(self._transaction_sync, fn)

    def _transaction_sync(self, fn: Callable[[sqlite3.Connection], Any]) -> Any:
        try:
            self.conn.execute("BEGIN")
            result = fn(self.conn)
            self.conn.commit()
            return result
        except Exception:
            self.conn.rollback()
            raise

    async def init_schema(self) -> None:
        queries = [
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                telegram_id INTEGER UNIQUE NOT NULL,
                username TEXT,
                first_name TEXT NOT NULL,
                last_name TEXT,
                language_code TEXT,
                phone TEXT,
                is_admin INTEGER NOT NULL DEFAULT 0,
                is_registered INTEGER NOT NULL DEFAULT 0,
                is_blocked INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS admins (
                telegram_id INTEGER PRIMARY KEY,
                is_superadmin INTEGER NOT NULL DEFAULT 0,
                added_by INTEGER,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS registrations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
                full_name TEXT NOT NULL,
                phone TEXT NOT NULL,
                age INTEGER NOT NULL,
                city TEXT NOT NULL,
                organization TEXT NOT NULL,
                specialization TEXT NOT NULL,
                experience_level TEXT NOT NULL,
                source TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'registered',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS participants (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                telegram_id INTEGER UNIQUE NOT NULL,
                username TEXT,
                first_name TEXT NOT NULL,
                last_name TEXT NOT NULL,
                phone TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'new',
                note TEXT NOT NULL DEFAULT '',
                lead_status TEXT NOT NULL DEFAULT 'new',
                admin_note TEXT NOT NULL DEFAULT '',
                contacted_by INTEGER,
                contacted_at TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS channels (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id INTEGER UNIQUE NOT NULL,
                username TEXT,
                title TEXT NOT NULL,
                invite_link TEXT,
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS required_channels (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id INTEGER UNIQUE NOT NULL,
                title TEXT NOT NULL,
                username TEXT,
                invite_link TEXT,
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS leads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
                full_name TEXT,
                phone TEXT,
                source TEXT NOT NULL DEFAULT 'bot_start',
                converted_to_registration INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS broadcasts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                admin_telegram_id INTEGER NOT NULL,
                message_text TEXT NOT NULL,
                target_type TEXT NOT NULL,
                total_count INTEGER NOT NULL DEFAULT 0,
                success_count INTEGER NOT NULL DEFAULT 0,
                failed_count INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS broadcast_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                admin_telegram_id INTEGER NOT NULL,
                message_text TEXT NOT NULL,
                total_count INTEGER NOT NULL DEFAULT 0,
                sent_count INTEGER NOT NULL DEFAULT 0,
                failed_count INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            """,
            "CREATE INDEX IF NOT EXISTS idx_users_registered ON users(is_registered);",
            "CREATE INDEX IF NOT EXISTS idx_users_blocked ON users(is_blocked);",
            "CREATE INDEX IF NOT EXISTS idx_participants_telegram_id ON participants(telegram_id);",
            "CREATE INDEX IF NOT EXISTS idx_participants_status ON participants(status);",
            "CREATE INDEX IF NOT EXISTS idx_participants_lead_status ON participants(lead_status);",
            "CREATE INDEX IF NOT EXISTS idx_channels_active ON channels(is_active);",
            "CREATE INDEX IF NOT EXISTS idx_leads_converted ON leads(converted_to_registration);",
            """
            INSERT OR IGNORE INTO channels (chat_id, username, title, invite_link, is_active, created_at, updated_at)
            SELECT chat_id, username, title, invite_link, is_active, created_at, CURRENT_TIMESTAMP
            FROM required_channels;
            """,
        ]
        for query in queries:
            await self._execute(query)

    async def upsert_user(self, tg_user: User, *, is_admin: bool = False) -> dict[str, Any]:
        await self._execute(
            """
            INSERT INTO users (
                telegram_id, username, first_name, last_name, language_code, is_admin, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(telegram_id) DO UPDATE SET
                username = excluded.username,
                first_name = excluded.first_name,
                last_name = excluded.last_name,
                language_code = excluded.language_code,
                is_admin = CASE WHEN users.is_admin = 1 OR excluded.is_admin = 1 THEN 1 ELSE 0 END,
                updated_at = CURRENT_TIMESTAMP;
            """,
            (
                tg_user.id,
                tg_user.username,
                tg_user.first_name,
                tg_user.last_name,
                tg_user.language_code,
                1 if is_admin else 0,
            ),
        )
        user = await self._fetchone("SELECT * FROM users WHERE telegram_id = ?;", (tg_user.id,))
        return user or {}

    async def ensure_superadmins(self, superadmin_ids: set[int]) -> None:
        if not superadmin_ids:
            return

        def txn(conn: sqlite3.Connection) -> None:
            for telegram_id in sorted(superadmin_ids):
                conn.execute(
                    """
                    INSERT INTO admins (telegram_id, is_superadmin)
                    VALUES (?, 1)
                    ON CONFLICT(telegram_id) DO UPDATE SET is_superadmin = 1;
                    """,
                    (telegram_id,),
                )
                conn.execute(
                    "UPDATE users SET is_admin = 1, updated_at = CURRENT_TIMESTAMP WHERE telegram_id = ?;",
                    (telegram_id,),
                )

        await self._transaction(txn)

    async def is_admin(self, telegram_id: int) -> bool:
        return bool(await self._fetchval("SELECT 1 FROM admins WHERE telegram_id = ? LIMIT 1;", (telegram_id,)))

    async def add_admin(self, telegram_id: int, *, added_by: int) -> None:
        def txn(conn: sqlite3.Connection) -> None:
            conn.execute(
                """
                INSERT INTO admins (telegram_id, is_superadmin, added_by)
                VALUES (?, 0, ?)
                ON CONFLICT(telegram_id) DO UPDATE SET added_by = excluded.added_by;
                """,
                (telegram_id, added_by),
            )
            conn.execute(
                "UPDATE users SET is_admin = 1, updated_at = CURRENT_TIMESTAMP WHERE telegram_id = ?;",
                (telegram_id,),
            )

        await self._transaction(txn)

    async def remove_admin(self, telegram_id: int) -> bool:
        is_superadmin = await self._fetchval(
            "SELECT is_superadmin FROM admins WHERE telegram_id = ?;",
            (telegram_id,),
        )
        if is_superadmin is None or int(is_superadmin) == 1:
            return False

        def txn(conn: sqlite3.Connection) -> None:
            conn.execute("DELETE FROM admins WHERE telegram_id = ?;", (telegram_id,))
            conn.execute(
                "UPDATE users SET is_admin = 0, updated_at = CURRENT_TIMESTAMP WHERE telegram_id = ?;",
                (telegram_id,),
            )

        await self._transaction(txn)
        return True

    async def list_admins(self) -> list[dict[str, Any]]:
        return await self._fetchall(
            """
            SELECT
                a.telegram_id,
                a.is_superadmin,
                a.added_by,
                a.created_at,
                u.username,
                u.first_name,
                u.last_name
            FROM admins a
            LEFT JOIN users u ON u.telegram_id = a.telegram_id
            ORDER BY a.is_superadmin DESC, a.created_at ASC, a.telegram_id ASC;
            """
        )

    async def ensure_lead(
        self,
        *,
        user_id: int,
        full_name: str | None,
        phone: str | None,
        source: str,
    ) -> None:
        await self._execute(
            """
            INSERT INTO leads (user_id, full_name, phone, source, updated_at)
            VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(user_id) DO UPDATE SET
                full_name = COALESCE(excluded.full_name, leads.full_name),
                phone = COALESCE(excluded.phone, leads.phone),
                source = excluded.source,
                updated_at = CURRENT_TIMESTAMP;
            """,
            (user_id, full_name, phone, source),
        )

    async def create_or_update_registration(
        self,
        *,
        user_id: int,
        full_name: str,
        phone: str,
        age: int,
        city: str,
        organization: str,
        specialization: str,
        experience_level: str,
        source: str,
    ) -> None:
        def txn(conn: sqlite3.Connection) -> None:
            conn.execute(
                """
                INSERT INTO registrations (
                    user_id, full_name, phone, age, city, organization, specialization,
                    experience_level, source, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(user_id) DO UPDATE SET
                    full_name = excluded.full_name,
                    phone = excluded.phone,
                    age = excluded.age,
                    city = excluded.city,
                    organization = excluded.organization,
                    specialization = excluded.specialization,
                    experience_level = excluded.experience_level,
                    source = excluded.source,
                    status = 'registered',
                    updated_at = CURRENT_TIMESTAMP;
                """,
                (
                    user_id,
                    full_name,
                    phone,
                    age,
                    city,
                    organization,
                    specialization,
                    experience_level,
                    source,
                ),
            )
            conn.execute(
                "UPDATE users SET phone = ?, is_registered = 1, updated_at = CURRENT_TIMESTAMP WHERE id = ?;",
                (phone, user_id),
            )
            conn.execute(
                """
                UPDATE leads
                SET full_name = ?, phone = ?, converted_to_registration = 1, updated_at = CURRENT_TIMESTAMP
                WHERE user_id = ?;
                """,
                (full_name, phone, user_id),
            )

        await self._transaction(txn)

    async def get_registration_by_telegram_id(self, telegram_id: int) -> dict[str, Any] | None:
        return await self._fetchone(
            """
            SELECT r.*, u.telegram_id, u.username
            FROM registrations r
            JOIN users u ON u.id = r.user_id
            WHERE u.telegram_id = ?;
            """,
            (telegram_id,),
        )

    async def get_participant_by_telegram_id(self, telegram_id: int) -> dict[str, Any] | None:
        return await self._fetchone(
            """
            SELECT
                id,
                telegram_id,
                username,
                first_name,
                last_name,
                phone,
                COALESCE(lead_status, status, 'new') AS status,
                COALESCE(admin_note, note, '') AS admin_note,
                contacted_by,
                contacted_at,
                created_at
            FROM participants
            WHERE telegram_id = ?;
            """,
            (telegram_id,),
        )

    async def create_participant(
        self,
        *,
        telegram_id: int,
        username: str | None,
        first_name: str,
        last_name: str,
        phone: str,
    ) -> None:
        def txn(conn: sqlite3.Connection) -> None:
            conn.execute(
                """
                INSERT INTO participants (
                    telegram_id, username, first_name, last_name, phone, status, note,
                    lead_status, admin_note, updated_at
                )
                VALUES (?, ?, ?, ?, ?, 'new', '', 'new', '', CURRENT_TIMESTAMP)
                ON CONFLICT(telegram_id) DO UPDATE SET
                    username = excluded.username,
                    first_name = excluded.first_name,
                    last_name = excluded.last_name,
                    phone = excluded.phone,
                    updated_at = CURRENT_TIMESTAMP;
                """,
                (telegram_id, username, first_name, last_name, phone),
            )
            conn.execute(
                """
                UPDATE users
                SET username = COALESCE(?, username),
                    first_name = ?,
                    last_name = ?,
                    phone = ?,
                    is_registered = 1,
                    updated_at = CURRENT_TIMESTAMP
                WHERE telegram_id = ?;
                """,
                (username, first_name, last_name, phone, telegram_id),
            )
            conn.execute(
                """
                UPDATE leads
                SET full_name = ?, phone = ?, converted_to_registration = 1, updated_at = CURRENT_TIMESTAMP
                WHERE user_id = (SELECT id FROM users WHERE telegram_id = ?);
                """,
                (f"{first_name} {last_name}", phone, telegram_id),
            )

        await self._transaction(txn)

    async def add_channel(
        self,
        *,
        chat_id: int,
        title: str,
        username: str | None,
        invite_link: str | None,
    ) -> None:
        await self._execute(
            """
            INSERT INTO channels (chat_id, title, username, invite_link, is_active, updated_at)
            VALUES (?, ?, ?, ?, 1, CURRENT_TIMESTAMP)
            ON CONFLICT(chat_id) DO UPDATE SET
                title = excluded.title,
                username = excluded.username,
                invite_link = excluded.invite_link,
                is_active = 1,
                updated_at = CURRENT_TIMESTAMP;
            """,
            (chat_id, title, username, invite_link),
        )

    async def add_required_channel(
        self,
        *,
        chat_id: int,
        title: str,
        username: str | None,
        invite_link: str | None,
    ) -> None:
        await self.add_channel(chat_id=chat_id, title=title, username=username, invite_link=invite_link)

    async def list_active_channels(self) -> list[dict[str, Any]]:
        return await self._fetchall(
            """
            SELECT id, chat_id, username, title, invite_link, created_at, updated_at
            FROM channels
            WHERE is_active = 1
            ORDER BY created_at ASC;
            """
        )

    async def list_required_channels(self) -> list[dict[str, Any]]:
        return await self.list_active_channels()

    async def deactivate_channel(self, channel_id: int) -> None:
        await self._execute(
            "UPDATE channels SET is_active = 0, updated_at = CURRENT_TIMESTAMP WHERE id = ?;",
            (channel_id,),
        )

    async def remove_required_channel(self, channel_id: int) -> None:
        await self.deactivate_channel(channel_id)

    async def count_participants(self) -> int:
        return int(await self._fetchval("SELECT COUNT(*) FROM participants;") or 0)

    async def count_active_channels(self) -> int:
        return int(await self._fetchval("SELECT COUNT(*) FROM channels WHERE is_active = 1;") or 0)

    async def get_last_registration_time(self) -> datetime | None:
        return await self._fetchval("SELECT MAX(created_at) AS last_registration FROM participants;")

    async def count_blocked_users(self) -> int:
        return int(
            await self._fetchval(
                """
                SELECT COUNT(*)
                FROM participants p
                JOIN users u ON u.telegram_id = p.telegram_id
                WHERE u.is_blocked = 1;
                """
            )
            or 0
        )

    async def count_broadcasts(self) -> int:
        return int(await self._fetchval("SELECT COUNT(*) FROM broadcast_log;") or 0)

    async def count_today_participants(self) -> int:
        return int(
            await self._fetchval(
                "SELECT COUNT(*) FROM participants WHERE DATE(created_at) = DATE('now', 'localtime');"
            )
            or 0
        )

    async def get_dashboard_stats(self) -> dict[str, int]:
        return {
            "total_users": int(await self._fetchval("SELECT COUNT(*) FROM users;") or 0),
            "registered_users": await self.count_participants(),
            "active_leads": int(
                await self._fetchval("SELECT COUNT(*) FROM leads WHERE converted_to_registration = 0;") or 0
            ),
            "required_channels": await self.count_active_channels(),
            "broadcasts": await self.count_broadcasts(),
            "blocked_users": await self.count_blocked_users(),
        }

    async def get_panel_overview(self) -> dict[str, Any]:
        return {
            "count": await self.count_participants(),
            "channel_count": await self.count_active_channels(),
            "last_registration": await self.get_last_registration_time(),
            "blocked_count": await self.count_blocked_users(),
            "broadcast_count": await self.count_broadcasts(),
            "lead_counts": await self.get_lead_counts_by_status(),
        }

    async def get_detailed_statistics(self) -> dict[str, Any]:
        return {
            "total": await self.count_participants(),
            "lead_counts": await self.get_lead_counts_by_status(),
            "today_count": await self.count_today_participants(),
            "channel_count": await self.count_active_channels(),
        }

    async def get_participants_page(self, *, page: int, per_page: int = 10) -> tuple[list[dict[str, Any]], int, int]:
        total = await self.count_participants()
        total_pages = max(1, math.ceil(total / per_page)) if total else 1
        page = min(max(page, 1), total_pages)
        offset = (page - 1) * per_page
        rows = await self._fetchall(
            """
            SELECT
                id, telegram_id, username, first_name, last_name, phone,
                COALESCE(lead_status, status, 'new') AS status,
                COALESCE(admin_note, note, '') AS admin_note,
                contacted_by, contacted_at, created_at
            FROM participants
            ORDER BY created_at DESC, id DESC
            LIMIT ? OFFSET ?;
            """,
            (per_page, offset),
        )
        return rows, total, total_pages

    async def search_participants(self, query: str, *, limit: int = 20) -> list[dict[str, Any]]:
        pattern = f"%{query.strip()}%"
        return await self._fetchall(
            """
            SELECT
                id, telegram_id, username, first_name, last_name, phone,
                COALESCE(lead_status, status, 'new') AS status,
                COALESCE(admin_note, note, '') AS admin_note,
                contacted_by, contacted_at, created_at
            FROM participants
            WHERE first_name LIKE ? COLLATE NOCASE
               OR last_name LIKE ? COLLATE NOCASE
               OR phone LIKE ?
            ORDER BY created_at DESC, id DESC
            LIMIT ?;
            """,
            (pattern, pattern, pattern, limit),
        )

    async def get_participant(self, participant_id: int) -> dict[str, Any] | None:
        return await self._fetchone(
            """
            SELECT
                id, telegram_id, username, first_name, last_name, phone,
                COALESCE(lead_status, status, 'new') AS status,
                COALESCE(admin_note, note, '') AS admin_note,
                contacted_by, contacted_at, created_at
            FROM participants
            WHERE id = ?;
            """,
            (participant_id,),
        )

    async def update_participant_status(self, participant_id: int, status: str) -> None:
        await self._execute(
            "UPDATE participants SET status = ?, lead_status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?;",
            (status, status, participant_id),
        )

    async def append_participant_note(self, *, participant_id: int, note: str, admin_telegram_id: int) -> None:
        current = await self.get_participant(participant_id)
        if not current:
            return
        stamp = f"[admin:{admin_telegram_id} | {datetime.now().strftime('%Y-%m-%d %H:%M')}] {note}"
        combined_note = f"{current.get('admin_note')}\n{stamp}".strip() if current.get("admin_note") else stamp
        await self._execute(
            """
            UPDATE participants
            SET note = ?, admin_note = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?;
            """,
            (combined_note, combined_note, participant_id),
        )

    async def list_participants(self, *, limit: int | None = 20) -> list[dict[str, Any]]:
        query = """
            SELECT
                id,
                telegram_id,
                username,
                first_name,
                last_name,
                TRIM(COALESCE(first_name, '') || ' ' || COALESCE(last_name, '')) AS full_name,
                phone,
                COALESCE(lead_status, status, 'new') AS status,
                COALESCE(admin_note, note, '') AS note,
                COALESCE(admin_note, note, '') AS admin_note,
                contacted_by,
                contacted_at,
                created_at
            FROM participants
            ORDER BY created_at DESC, id DESC
        """
        if limit is None:
            return await self._fetchall(query + ";")
        return await self._fetchall(query + " LIMIT ?;", (limit,))

    async def list_leads(self, *, limit: int | None = 20) -> list[dict[str, Any]]:
        query = """
            SELECT
                l.full_name,
                l.phone,
                l.source,
                l.created_at,
                u.telegram_id,
                u.username,
                u.first_name,
                u.last_name
            FROM leads l
            JOIN users u ON u.id = l.user_id
            WHERE l.converted_to_registration = 0
            ORDER BY l.created_at DESC
        """
        if limit is None:
            return await self._fetchall(query + ";")
        return await self._fetchall(query + " LIMIT ?;", (limit,))

    async def get_participant_recipients(self) -> list[int]:
        rows = await self._fetchall(
            """
            SELECT p.telegram_id
            FROM participants p
            LEFT JOIN users u ON u.telegram_id = p.telegram_id
            WHERE COALESCE(u.is_blocked, 0) = 0
            ORDER BY p.id ASC;
            """
        )
        return [int(row["telegram_id"]) for row in rows]

    async def get_lead_counts_by_status(self) -> dict[str, int]:
        rows = await self._fetchall(
            """
            SELECT COALESCE(lead_status, status, 'new') AS status, COUNT(*) AS count
            FROM participants
            GROUP BY COALESCE(lead_status, status, 'new');
            """
        )
        counts = {"new": 0, "contacted": 0, "confirmed": 0, "rejected": 0}
        for row in rows:
            status = row["status"]
            if status in counts:
                counts[status] = int(row["count"])
        return counts

    async def get_leads_by_status(self, status: str | None = None) -> list[dict[str, Any]]:
        if status and status != "all":
            return await self._fetchall(
                """
                SELECT
                    id, telegram_id, username, first_name, last_name, phone,
                    COALESCE(lead_status, status, 'new') AS status,
                    COALESCE(admin_note, note, '') AS admin_note,
                    contacted_by, contacted_at, created_at
                FROM participants
                WHERE COALESCE(lead_status, status, 'new') = ?
                ORDER BY created_at DESC, id DESC;
                """,
                (status,),
            )
        return await self._fetchall(
            """
            SELECT
                id, telegram_id, username, first_name, last_name, phone,
                COALESCE(lead_status, status, 'new') AS status,
                COALESCE(admin_note, note, '') AS admin_note,
                contacted_by, contacted_at, created_at
            FROM participants
            ORDER BY created_at DESC, id DESC;
            """
        )

    async def get_lead_by_id(self, participant_id: int) -> dict[str, Any] | None:
        return await self.get_participant(participant_id)

    async def update_lead_status(self, participant_id: int, new_status: str, admin_id: int) -> tuple[str, dict[str, Any] | None]:
        current = await self.get_lead_by_id(participant_id)
        if not current:
            return "new", None
        await self._execute(
            """
            UPDATE participants
            SET status = ?, lead_status = ?, contacted_by = ?, contacted_at = CURRENT_TIMESTAMP, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?;
            """,
            (new_status, new_status, admin_id, participant_id),
        )
        updated = await self.get_lead_by_id(participant_id)
        return str(current.get("status") or "new"), updated

    async def update_lead_note(self, participant_id: int, note: str) -> dict[str, Any] | None:
        await self._execute(
            """
            UPDATE participants
            SET admin_note = ?, note = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?;
            """,
            (note, note, participant_id),
        )
        return await self.get_lead_by_id(participant_id)

    async def get_broadcast_recipients(self, target_type: str) -> list[int]:
        if target_type == "registered":
            return await self.get_participant_recipients()
        if target_type == "leads":
            rows = await self._fetchall(
                """
                SELECT u.telegram_id
                FROM leads l
                JOIN users u ON u.id = l.user_id
                WHERE l.converted_to_registration = 0 AND u.is_blocked = 0;
                """
            )
            return [int(row["telegram_id"]) for row in rows]
        rows = await self._fetchall("SELECT telegram_id FROM users WHERE is_blocked = 0;")
        return [int(row["telegram_id"]) for row in rows]

    async def mark_user_blocked(self, telegram_id: int, *, blocked: bool) -> None:
        await self._execute(
            "UPDATE users SET is_blocked = ?, updated_at = CURRENT_TIMESTAMP WHERE telegram_id = ?;",
            (1 if blocked else 0, telegram_id),
        )

    async def log_broadcast(
        self,
        *,
        admin_telegram_id: int,
        message_text: str,
        total_count: int,
        sent_count: int,
        failed_count: int,
    ) -> None:
        def txn(conn: sqlite3.Connection) -> None:
            conn.execute(
                """
                INSERT INTO broadcast_log (admin_telegram_id, message_text, total_count, sent_count, failed_count)
                VALUES (?, ?, ?, ?, ?);
                """,
                (admin_telegram_id, message_text, total_count, sent_count, failed_count),
            )
            conn.execute(
                """
                INSERT INTO broadcasts (
                    admin_telegram_id, message_text, target_type, total_count, success_count, failed_count
                )
                VALUES (?, ?, 'participants', ?, ?, ?);
                """,
                (admin_telegram_id, message_text, total_count, sent_count, failed_count),
            )

        await self._transaction(txn)

    async def save_broadcast_result(
        self,
        *,
        admin_telegram_id: int,
        message_text: str,
        target_type: str,
        total_count: int,
        success_count: int,
        failed_count: int,
    ) -> None:
        await self.log_broadcast(
            admin_telegram_id=admin_telegram_id,
            message_text=message_text,
            total_count=total_count,
            sent_count=success_count,
            failed_count=failed_count,
        )
