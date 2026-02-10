from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
src_dir = ROOT / "src"
if str(src_dir) not in sys.path:
    sys.path.insert(0, str(src_dir))

from pricetrack.adapters import get_adapter
from pricetrack.db import create_db_and_tables, get_session
from pricetrack.ingest import ensure_platform, insert_snapshot_and_event, upsert_listing
from pricetrack.models import MonitoredTarget, Listing, Platform
from datetime import datetime, timezone
from sqlmodel import select


def run_crawl_for_url(session, platform, url, adapter, max_pages):
    total = 0
    inserted = 0
    updated = 0
    changed = 0
    print(f"--- Crawling URL: {url} ---")
    for item in adapter.crawl(url, max_pages=max_pages):
        listing = upsert_listing(
            session=session,
            platform_id=platform.id,
            external_id=item["external_id"],
            url=item["url"],
            title=item.get("title"),
            seller_type=item.get("seller_type"),
            seller_name=item.get("seller_name"),
            seller_id=item.get("seller_id"),
            location_text=item.get("location_text"),
            published_at=item.get("published_at"),
            raw_json=item.get("raw_json"),
        )
        is_new = (listing.first_seen_at == listing.last_seen_at)
        if is_new:
            inserted += 1
        else:
            updated += 1
            
        snapshot = insert_snapshot_and_event(
            session=session,
            listing=listing,
            price_cny=item.get("price_cny"),
            mileage_km=item.get("mileage_km"),
            attributes_json=item.get("attributes_json"),
        )
        if snapshot:
            changed += 1
            status = "[NEW]" if is_new else "[PRICE CHANGE]"
            price_display = f"{item.get('price_cny')//10000}万" if item.get('price_cny') else "价格未知"
            print(f"  {status} {listing.title}: {price_display}")
            
        total += 1
    session.commit()
    print(f"Finished: {total} seen, {inserted} new items, {changed} content updates (price/mileage)")
    return total


def main() -> None:
    parser = argparse.ArgumentParser(description="Universal Car Crawler")
    parser.add_argument(
        "--start-url",
        default=None,
        help="Specific city or search page URL (if omitted, use Monitored Targets)",
    )
    parser.add_argument("--platform", default="guazi", help="Platform code (guazi, dongchedi)")
    parser.add_argument("--target-id", type=int, default=None, help="Run a specific monitored target by ID")
    parser.add_argument("--force", action="store_true", help="Ignore interval check and force crawl all targets")
    parser.add_argument("--max-pages", type=int, default=2)
    args = parser.parse_args()

    create_db_and_tables()

    with get_session() as session:
        # Pre-ensure platforms exist
        platforms_map = {
            "guazi": ensure_platform(session, "guazi", "瓜子二手车", "https://www.guazi.com"),
            "dongchedi": ensure_platform(session, "dongchedi", "懂车帝", "https://www.dongchedi.com"),
        }
        
        if args.start_url:
            platform = platforms_map.get(args.platform)
            adapter = get_adapter(args.platform)
            run_crawl_for_url(session, platform, args.start_url, adapter, args.max_pages)
        elif args.target_id:
            target = session.get(MonitoredTarget, args.target_id)
            if target:
                print(f"Force executing target {target.id}: {target.name}")
                platform = platforms_map.get(target.platform)
                adapter = get_adapter(target.platform)
                run_crawl_for_url(session, platform, target.url, adapter, args.max_pages)
                target.last_run_at = datetime.now(timezone.utc)
                session.add(target)
                session.commit()
            else:
                print(f"Target ID {args.target_id} not found.")
        else:
            # Run all monitored targets
            targets = session.exec(select(MonitoredTarget).where(MonitoredTarget.is_active == True)).all()
            if not targets:
                print("No active monitored targets found. Use --start-url or add targets in UI.")
                return
            
            for target in targets:
                # Check interval
                now = datetime.now(timezone.utc)
                if not args.force and target.last_run_at:
                    elapsed = (now - target.last_run_at.replace(tzinfo=timezone.utc)).total_seconds() / 60
                    if elapsed < target.interval_minutes:
                        print(f"Skipping {target.name}: last run was {int(elapsed)}m ago (interval: {target.interval_minutes}m)")
                        continue

                print(f"Executing task: {target.name} ({target.platform})")
                platform = platforms_map.get(target.platform)
                adapter = get_adapter(target.platform)
                run_crawl_for_url(session, platform, target.url, adapter, args.max_pages)
                target.last_run_at = now
                session.add(target)
                session.commit()


if __name__ == "__main__":
    main()
