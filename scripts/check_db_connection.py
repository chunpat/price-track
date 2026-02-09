from __future__ import annotations

import sys
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from sqlalchemy import create_engine

ROOT = Path(__file__).resolve().parents[1]
src_dir = ROOT / "src"
if str(src_dir) not in sys.path:
    sys.path.insert(0, str(src_dir))

from pricetrack.settings import settings


def check_connection(database_url: str) -> None:
    engine = create_engine(database_url)
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except OperationalError as exc:
        raise SystemExit(
            "Unable to connect to the database. "
            "Please verify DATABASE_URL and network access.\n" + str(exc)
        ) from exc


def main() -> None:
    print("Checking database connectivity for:", settings.database_url)
    check_connection(settings.database_url)
    print("✅ Database connection successful.")


if __name__ == "__main__":
    main()