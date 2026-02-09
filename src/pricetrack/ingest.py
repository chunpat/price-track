from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from typing import Optional

from sqlmodel import Session, select

from .models import Listing, ListingPriceEvent, ListingSnapshot, Platform


def ensure_platform(session: Session, code: str, name: str, base_url: str | None) -> Platform:
    platform = session.exec(select(Platform).where(Platform.code == code)).first()
    if platform:
        if base_url and platform.base_url != base_url:
            platform.base_url = base_url
            session.add(platform)
            session.commit()
        return platform
    platform = Platform(code=code, name=name, base_url=base_url)
    session.add(platform)
    session.commit()
    session.refresh(platform)
    return platform


def _hash_snapshot(
    price_cny: Optional[int],
    mileage_km: Optional[int],
    title: Optional[str],
    location_text: Optional[str],
    attributes_json: Optional[dict],
) -> str:
    raw = f"{price_cny}|{mileage_km}|{title}|{location_text}|{attributes_json}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


def upsert_listing(
    session: Session,
    platform_id: int,
    external_id: str,
    url: str,
    title: Optional[str],
    seller_type: Optional[str],
    seller_name: Optional[str],
    seller_id: Optional[str],
    location_text: Optional[str],
    published_at: Optional[datetime],
    raw_json: Optional[dict],
) -> Listing:
    listing = session.exec(
        select(Listing).where(
            Listing.platform_id == platform_id,
            Listing.external_id == external_id,
        )
    ).first()

    now = datetime.now(timezone.utc)
    if listing:
        listing.url = url
        listing.title = title or listing.title
        listing.seller_type = seller_type or listing.seller_type
        listing.seller_name = seller_name or listing.seller_name
        listing.seller_id = seller_id or listing.seller_id
        listing.location_text = location_text or listing.location_text
        listing.published_at = published_at or listing.published_at
        listing.last_seen_at = now
        listing.last_crawled_at = now
        if raw_json:
            listing.raw_json = raw_json
        session.add(listing)
        session.commit()
        session.refresh(listing)
        return listing

    listing = Listing(
        platform_id=platform_id,
        external_id=external_id,
        url=url,
        title=title,
        seller_type=seller_type,
        seller_name=seller_name,
        seller_id=seller_id,
        location_text=location_text,
        published_at=published_at,
        first_seen_at=now,
        last_seen_at=now,
        last_crawled_at=now,
        raw_json=raw_json,
    )
    session.add(listing)
    session.commit()
    session.refresh(listing)
    return listing


def insert_snapshot_and_event(
    session: Session,
    listing: Listing,
    price_cny: Optional[int],
    mileage_km: Optional[int],
    attributes_json: Optional[dict],
) -> ListingSnapshot | None:
    content_hash = _hash_snapshot(
        price_cny,
        mileage_km,
        listing.title,
        listing.location_text,
        attributes_json,
    )

    last_snapshot = session.exec(
        select(ListingSnapshot)
        .where(ListingSnapshot.listing_id == listing.id)
        .order_by(ListingSnapshot.captured_at.desc())
    ).first()

    if last_snapshot and last_snapshot.content_hash == content_hash:
        return None

    snapshot = ListingSnapshot(
        listing_id=listing.id,
        price_cny=price_cny,
        mileage_km=mileage_km,
        attributes_json=attributes_json,
        content_hash=content_hash,
    )
    session.add(snapshot)
    
    # Update latest stats on listing
    listing.latest_price_cny = price_cny
    listing.latest_mileage_km = mileage_km
    
    # Update price trends
    if price_cny is not None:
        if listing.price_start_cny is None:
            listing.price_start_cny = price_cny
        
        if listing.price_low_cny is None or price_cny < listing.price_low_cny:
            listing.price_low_cny = price_cny
            
        if listing.price_high_cny is None or price_cny > listing.price_high_cny:
            listing.price_high_cny = price_cny
            
    session.add(listing)

    session.commit()
    session.refresh(snapshot)

    if last_snapshot and last_snapshot.price_cny is not None and price_cny is not None:
        if last_snapshot.price_cny != price_cny:
            event = ListingPriceEvent(
                listing_id=listing.id,
                event_at=snapshot.captured_at,
                old_price_cny=last_snapshot.price_cny,
                new_price_cny=price_cny,
                delta_cny=price_cny - last_snapshot.price_cny,
                snapshot_id=snapshot.id,
            )
            session.add(event)
            session.commit()

    return snapshot
