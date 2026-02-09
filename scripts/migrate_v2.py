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

def migrate_and_populate():
    with get_session() as session:
        # 1. Add columns individually to handle partial failures
        print("Migrating schema...")
        cols = [
            "latest_price_cny INTEGER",
            "latest_mileage_km INTEGER",
            "price_start_cny INTEGER",
            "price_low_cny INTEGER",
            "price_high_cny INTEGER"
        ]
        for col in cols:
            col_name = col.split()[0]
            try:
                session.execute(text(f"ALTER TABLE listing ADD COLUMN {col}"))
                session.commit()
                print(f"Column '{col_name}' added.")
            except Exception as e:
                if "1060" in str(e):
                    print(f"Column '{col_name}' already exists.")
                else:
                    print(f"Error adding '{col_name}': {e}")
                session.rollback()

        # 2. Populate data
        print("Populating latest stats and trends...")
        listings = session.query(Listing).all()
        for l in listings:
            all_snapshots = session.query(ListingSnapshot).filter(ListingSnapshot.listing_id == l.id).order_by(ListingSnapshot.captured_at.asc()).all()
            if all_snapshots:
                l.latest_price_cny = all_snapshots[-1].price_cny
                l.latest_mileage_km = all_snapshots[-1].mileage_km
                
                prices = [s.price_cny for s in all_snapshots if s.price_cny is not None]
                if prices:
                    l.price_start_cny = prices[0]
                    l.price_low_cny = min(prices)
                    l.price_high_cny = max(prices)
                session.add(l)
        session.commit()
        print(f"Updated {len(listings)} listings.")

if __name__ == "__main__":
    migrate_and_populate()
