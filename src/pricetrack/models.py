from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional, List

from sqlalchemy import Column, JSON
from sqlalchemy.orm import relationship
from sqlmodel import Field, SQLModel, Relationship


class Platform(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    code: str = Field(index=True, unique=True)
    name: str
    base_url: Optional[str] = None
    
    listings: List["Listing"] = Relationship(sa_relationship=relationship("Listing", back_populates="platform"))


class Listing(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    platform_id: int = Field(foreign_key="platform.id", index=True)
    external_id: str = Field(index=True)
    
    platform: "Platform" = Relationship(sa_relationship=relationship("Platform", back_populates="listings"))
    
    url: str
    title: Optional[str] = None
    seller_type: Optional[str] = None
    seller_name: Optional[str] = None
    seller_id: Optional[str] = None
    location_text: Optional[str] = None
    status: str = "active"
    first_seen_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    last_seen_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    last_crawled_at: Optional[datetime] = None
    published_at: Optional[datetime] = None
    vehicle_fingerprint: Optional[str] = None
    latest_price_cny: Optional[int] = None
    latest_mileage_km: Optional[int] = None
    # 价格追踪统计
    price_start_cny: Optional[int] = None
    price_low_cny: Optional[int] = None
    price_high_cny: Optional[int] = None
    
    raw_json: Optional[dict] = Field(default=None, sa_column=Column(JSON))


class ListingSnapshot(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    listing_id: int = Field(foreign_key="listing.id", index=True)
    captured_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), index=True)
    price_cny: Optional[int] = None
    mileage_km: Optional[int] = None
    attributes_json: Optional[dict] = Field(default=None, sa_column=Column(JSON))
    content_hash: str = Field(index=True)


class ListingPriceEvent(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    listing_id: int = Field(foreign_key="listing.id", index=True)
    event_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), index=True)
    old_price_cny: Optional[int] = None
    new_price_cny: Optional[int] = None
    delta_cny: Optional[int] = None
    snapshot_id: int = Field(foreign_key="listingsnapshot.id")


class MonitoredTarget(SQLModel, table=True):
    __tablename__ = "monitored_target"
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True)  # 例如 "Tesla Model Y"
    url: str  # 抓取的起始 URL
    platform: str = Field(default="guazi")
    interval_minutes: int = Field(default=60) # 监控间隔
    is_active: bool = Field(default=True)
    last_run_at: Optional[datetime] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
