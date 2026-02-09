import sys
from pathlib import Path
from sqlalchemy import text

# Add src to sys.path
ROOT = Path(__file__).resolve().parents[1]
src_dir = ROOT / "src"
if str(src_dir) not in sys.path:
    sys.path.insert(0, str(src_dir))

from pricetrack.db import get_session
from pricetrack.models import Listing, ListingSnapshot

def debug_data():
    with get_session() as session:
        mys = session.query(Listing).filter(Listing.title.contains("Model Y")).all()
        print(f"Model Y found in DB: {len(mys)}")
        for l in mys:
            print(f"- {l.title} (ID: {l.id})")

if __name__ == "__main__":
    debug_data()
