from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Body
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlmodel import Session, select, delete

from .adapters import get_adapter
from .db import create_db_and_tables, get_session
from .models import Listing, ListingPriceEvent, ListingSnapshot, MonitoredTarget, Platform

app = FastAPI(title="priceTrack", version="0.1.0")

# Setup paths
BASE_DIR = Path(__file__).resolve().parent
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")


@app.on_event("startup")
def on_startup() -> None:
    create_db_and_tables()


def session_dep() -> Session:
    with get_session() as session:
        yield session


# --- Frontend Routes ---

@app.get("/", response_class=HTMLResponse)
def index(
    request: Request,
    q: Optional[str] = None,
    session: Session = Depends(session_dep),
):
    # 聚合查询：按标题分组，统计最低价、平均价、总数
    # 为了方便，这里我们用 Python 逻辑进行聚合，或者使用高级 SQL
    stmt = select(Listing)
    if q:
        for word in q.split():
            stmt = stmt.where(Listing.title.contains(word))
    
    all_listings = session.exec(stmt).all()
    
    # Python 聚合处理
    model_groups = {}
    for l in all_listings:
        title = l.title
        if title not in model_groups:
            model_groups[title] = {
                "title": title,
                "count": 0,
                "min_price": float('inf'),
                "max_price": 0,
                "total_price": 0,
                "min_price_mileage": 0,
                "sample_id": l.id # 用于显示详情的参考
            }
        
        g = model_groups[title]
        g["count"] += 1
        price = l.latest_price_cny or 0
        g["total_price"] += price
        if price < g["min_price"]:
            g["min_price"] = price
            g["min_price_mileage"] = l.latest_mileage_km or 0
        if price > g["max_price"]:
            g["max_price"] = price

    # 过滤掉无效数据并排序
    sorted_groups = []
    for g in model_groups.values():
        if g["count"] > 0:
            g["avg_price"] = g["total_price"] / g["count"]
            sorted_groups.append(g)
    
    sorted_groups.sort(key=lambda x: x["count"], reverse=True)

    return templates.TemplateResponse(
        "index.html",
        {"request": request, "groups": sorted_groups, "q": q}
    )


@app.get("/model-listings", response_class=HTMLResponse)
def list_model_variants(
    request: Request,
    title: str,
    session: Session = Depends(session_dep),
):
    stmt = select(Listing).where(Listing.title == title).order_by(Listing.latest_price_cny.asc())
    listings = session.exec(stmt).all()
    
    return templates.TemplateResponse(
        "model_variants.html",
        {"request": request, "title": title, "listings": listings}
    )


@app.get("/view/{listing_id}", response_class=HTMLResponse)
def view_listing(
    request: Request,
    listing_id: int,
    session: Session = Depends(session_dep),
):
    listing = session.get(Listing, listing_id)
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")

    snapshots = session.exec(
        select(ListingSnapshot)
        .where(ListingSnapshot.listing_id == listing_id)
        .where(ListingSnapshot.price_cny.is_not(None))
        .order_by(ListingSnapshot.captured_at.asc())
    ).all()

    # Prepare data for Chart.js
    history_data = [
        {
            "date": s.captured_at.strftime("%Y-%m-%d %H:%M"),
            "price": s.price_cny
        }
        for s in snapshots
    ]

    return templates.TemplateResponse(
        "detail.html",
        {
            "request": request, 
            "listing": listing, 
            "history_json": json.dumps(history_data)
        }
    )

# --- Monitoring Routes ---

@app.get("/monitor", response_class=HTMLResponse)
def monitor_page(request: Request, session: Session = Depends(session_dep)):
    from .settings import settings
    from .models import Platform
    
    targets = session.exec(select(MonitoredTarget).order_by(MonitoredTarget.created_at.desc())).all()
    platforms = session.exec(select(Platform)).all()
    
    return templates.TemplateResponse(
        "monitor.html", 
        {
            "request": request, 
            "targets": targets,
            "platforms": platforms,
            "predefined_paths": settings.monitored_paths
        }
    )


@app.post("/monitor/check")
def check_monitor(payload: dict = Body(...)):
    url = payload.get("url")
    platform_code = payload.get("platform", "guazi")
    if not url:
        return {"found": 0}
    
    try:
        adapter = get_adapter(platform_code)
        html = adapter._get_html(url)
        # Using existing parser to see if products are found
        results = list(adapter.parse_listing_page(html, url))
        return {"found": len(results)}
    except Exception as e:
        print(f"Check failed: {e}")
        return {"found": 0, "error": str(e)}


@app.post("/monitor/add")
def add_monitor(payload: dict = Body(...), session: Session = Depends(session_dep)):
    name = payload.get("name")
    url = payload.get("url")
    platform = payload.get("platform", "guazi")
    interval = payload.get("interval", 60)
    if not name or not url:
        raise HTTPException(status_code=400, detail="Missing name or url")
    
    target = MonitoredTarget(
        name=name, 
        url=url, 
        platform=platform,
        interval_minutes=int(interval)
    )
    session.add(target)
    session.commit()
    return {"status": "ok"}


@app.delete("/monitor/{target_id}")
def delete_monitor(target_id: int, session: Session = Depends(session_dep)):
    target = session.get(MonitoredTarget, target_id)
    if target:
        session.delete(target)
        session.commit()
    return {"status": "ok"}


# --- API Routes ---

@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/listings")
def list_listings(
    q: Optional[str] = Query(None, description="Search by title (e.g. Model Y 2022)"),
    min_price: Optional[int] = Query(None, description="Min price in CNY"),
    max_price: Optional[int] = Query(None, description="Max price in CNY"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    session: Session = Depends(session_dep),
) -> list[Listing]:
    stmt = select(Listing)
    if q:
        # Support multiple keywords separated by space
        for word in q.split():
            stmt = stmt.where(Listing.title.contains(word))
    
    if min_price is not None:
        stmt = stmt.where(Listing.latest_price_cny >= min_price)
    if max_price is not None:
        stmt = stmt.where(Listing.latest_price_cny <= max_price)
    
    listings = session.exec(
        stmt.order_by(Listing.last_seen_at.desc()).offset(offset).limit(limit)
    ).all()
    return listings


@app.get("/listings/{listing_id}")
def get_listing(
    listing_id: int,
    session: Session = Depends(session_dep),
) -> dict:
    listing = session.get(Listing, listing_id)
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")

    snapshots = session.exec(
        select(ListingSnapshot)
        .where(ListingSnapshot.listing_id == listing_id)
        .order_by(ListingSnapshot.captured_at.asc())
    ).all()

    events = session.exec(
        select(ListingPriceEvent)
        .where(ListingPriceEvent.listing_id == listing_id)
        .order_by(ListingPriceEvent.event_at.desc())
    ).all()

    # 构造历史趋势数据格式
    history = [
        {"time": s.captured_at, "price": s.price_cny}
        for s in snapshots if s.price_cny is not None
    ]

    return {
        "listing": listing,
        "summary": {
            "current_price": listing.latest_price_cny,
            "start_price": listing.price_start_cny,
            "lowest_price": listing.price_low_cny,
            "highest_price": listing.price_high_cny,
            "total_changes": len(events),
        },
        "price_history": history,
        "price_events": events,
    }
