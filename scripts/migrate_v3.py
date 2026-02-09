import sys
from pathlib import Path
from sqlalchemy import text

# Add src to sys.path
ROOT = Path(__file__).resolve().parents[1]
src_dir = ROOT / "src"
if str(src_dir) not in sys.path:
    sys.path.insert(0, str(src_dir))

from pricetrack.db import get_session

def migrate_v3():
    with get_session() as session:
        print("Migrating monitored_target table...")
        try:
            session.execute(text("ALTER TABLE monitored_target ADD COLUMN interval_minutes INTEGER DEFAULT 60"))
            session.commit()
            print("Column 'interval_minutes' added.")
        except Exception as e:
            if "1060" in str(e):
                print("Column 'interval_minutes' already exists.")
            else:
                print(f"Error: {e}")
            session.rollback()

if __name__ == "__main__":
    migrate_v3()
