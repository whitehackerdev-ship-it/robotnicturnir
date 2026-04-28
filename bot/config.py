from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv


def _parse_admin_ids(raw_value: str) -> set[int]:
    admin_ids: set[int] = set()
    for chunk in raw_value.split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        admin_ids.add(int(chunk))
    return admin_ids


def _parse_int(raw_value: str, default: int) -> int:
    value = raw_value.strip()
    if not value:
        return default
    return int(value)


@dataclass(slots=True)
class Config:
    bot_token: str
    database_path: str
    superadmin_ids: set[int]
    admin_password: str
    event_name: str
    log_level: str
    webhook_base_url: str
    webhook_path: str
    webhook_host: str
    webhook_port: int
    webhook_secret: str
    webhook_ip_address: str

    @property
    def webhook_enabled(self) -> bool:
        return bool(self.webhook_base_url)

    @property
    def webhook_url(self) -> str:
        return f"{self.webhook_base_url.rstrip('/')}{self.webhook_path}"


def load_config(env_file: str | None = None) -> Config:
    load_dotenv(env_file)

    bot_token = os.getenv("BOT_TOKEN", "").strip()
    database_path = os.getenv("DATABASE_PATH", "").strip()
    if not database_path:
        legacy_url = os.getenv("DATABASE_URL", "").strip()
        if legacy_url.startswith("sqlite:///"):
            database_path = legacy_url.removeprefix("sqlite:///")
        elif legacy_url:
            database_path = legacy_url
        else:
            database_path = "data/whitehacker_bot.db"

    if not bot_token:
        raise ValueError("BOT_TOKEN is not set")

    admin_password = os.getenv("ADMIN_PASSWORD", "Robotnic2026!").strip() or "Robotnic2026!"
    webhook_path = os.getenv("WEBHOOK_PATH", "/telegram/webhook").strip() or "/telegram/webhook"
    if not webhook_path.startswith("/"):
        webhook_path = f"/{webhook_path}"

    return Config(
        bot_token=bot_token,
        database_path=database_path,
        superadmin_ids=_parse_admin_ids(os.getenv("SUPERADMIN_IDS", "")),
        admin_password=admin_password,
        event_name=os.getenv("EVENT_NAME", "Whitehacker IT Event").strip() or "Whitehacker IT Event",
        log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
        webhook_base_url=os.getenv("WEBHOOK_BASE_URL", "").strip(),
        webhook_path=webhook_path,
        webhook_host=os.getenv("WEBHOOK_HOST", "127.0.0.1").strip() or "127.0.0.1",
        webhook_port=_parse_int(os.getenv("WEBHOOK_PORT", "8080"), 8080),
        webhook_secret=os.getenv("WEBHOOK_SECRET", "").strip(),
        webhook_ip_address=os.getenv("WEBHOOK_IP_ADDRESS", "").strip(),
    )
