from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy.engine import make_url

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


@dataclass(frozen=True, slots=True)
class Settings:
    bot_token: str
    database_url: str


def get_settings() -> Settings:
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token or token == "PASTE_YOUR_TOKEN_HERE":
        raise RuntimeError(
            "BOT_TOKEN is missing. Add your token to the .env file in the project root."
        )

    database_url = os.getenv(
        "DATABASE_URL",
        "sqlite+aiosqlite:///./data/galatea.db",
    ).strip()

    # Create the parent folder for a file-based SQLite database.
    parsed_url = make_url(database_url)
    if parsed_url.drivername.startswith("sqlite") and parsed_url.database:
        if parsed_url.database != ":memory:":
            database_path = Path(parsed_url.database)
            if not database_path.is_absolute():
                database_path = PROJECT_ROOT / database_path
            database_path.parent.mkdir(parents=True, exist_ok=True)

    return Settings(bot_token=token, database_url=database_url)
