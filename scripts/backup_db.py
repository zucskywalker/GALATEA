from __future__ import annotations

import os
import sqlite3
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")


def main() -> None:
    database_url = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///./data/galatea.db")
    parsed = make_url(database_url)
    if not parsed.drivername.startswith("sqlite") or not parsed.database or parsed.database == ":memory:":
        raise SystemExit("This backup script currently supports file-based SQLite databases only.")

    source_path = Path(parsed.database)
    if not source_path.is_absolute():
        source_path = ROOT / source_path
    if not source_path.exists():
        raise SystemExit(f"Database file not found: {source_path}")

    backup_dir = ROOT / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    destination_path = backup_dir / f"galatea_{stamp}.db"

    # SQLite's backup API creates a consistent copy, even if the source uses WAL mode.
    with sqlite3.connect(source_path) as source, sqlite3.connect(destination_path) as destination:
        source.backup(destination)

    print(f"Backup created: {destination_path}")


if __name__ == "__main__":
    main()
