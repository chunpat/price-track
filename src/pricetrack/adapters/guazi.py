from __future__ import annotations

import re
import time
from datetime import datetime, timezone
from typing import Iterable
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from ..settings import settings

DETAIL_URL_RE = re.compile(r"/(?:car-detail|buy)/\w*\d+\.html?")
PRICE_RE = re.compile(r"(\d+(?:\.\d+)?)\s*万")
MILEAGE_RE = re.compile(r"(\d+(?:\.\d+)?)\s*万(?:公里)?")


def _get_html(url: str) -> str:
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Referer": "https://www.guazi.com/",
    }
    resp = requests.get(url, headers=headers, timeout=settings.request_timeout)
    resp.raise_for_status()
    return resp.text


def parse_listing_page(html: str, base_url: str) -> Iterable[dict]:
    soup = BeautifulSoup(html, "lxml")
    items = soup.find_all("div", class_="car-item")
    if not items:
        # Fallback for older layout or RSC stream
        # Try finding all <a> with title classes
        items = soup.select(".car-list-box .car-item")

    for item in items:
        # Link and Title
        link_tag = item.find("a", class_="car-item__info-title")
        if not link_tag:
            # try finding any a with href /car-detail/
            link_tag = item.select_one('a[href*="/car-detail/"]')
        
        if not link_tag:
            continue
            
        href = link_tag.get("href")
        url = urljoin(base_url, href)
        title = link_tag.get_text(strip=True)
        
        # ID: /car-detail/c162737393239913.html -> c162737393239913
        external_id = href.rstrip("/").split("/")[-1].replace(".html", "").replace(".htm", "")
        
        # Details (2025年 | 0.48万公里 | 南宁)
        desc_tag = item.find("div", class_="car-item__info-desc")
        desc_text = desc_tag.get_text(strip=True) if desc_tag else ""
        
        mileage_km = None
        location_text = None
        if desc_text:
            parts = [p.strip() for p in desc_text.split("|")]
            for p in parts:
                if "公里" in p:
                    # 0.48万公里 or 100公里
                    m_match = re.search(r"(\d+(?:\.\d+)?)\s*万", p)
                    if m_match:
                        mileage_km = int(float(m_match.group(1)) * 10000)
                    else:
                        m_match = re.search(r"(\d+)\s*公里", p)
                        if m_match:
                            mileage_km = int(m_match.group(1))
                elif any(c.isalpha() for c in p) and "年" not in p:
                    location_text = p

        # Price
        price_val_tag = item.find("span", class_="car-item__info-price-value")
        price_cny = None
        if price_val_tag:
            try:
                price_cny = int(float(price_val_tag.get_text(strip=True)) * 10000)
            except (ValueError, TypeError):
                pass
        
        yield {
            "external_id": external_id,
            "url": url,
            "title": title,
            "price_cny": price_cny,
            "mileage_km": mileage_km,
            "location_text": location_text,
            "attributes_json": {
                "desc": desc_text,
            },
            "raw_json": {
                "crawled_at": datetime.now(timezone.utc).isoformat(),
                "source": "guazi",
            }
        }


def crawl(start_url: str, max_pages: int | None = None) -> Iterable[dict]:
    max_pages = max_pages or settings.max_pages
    base_url = "https://www.guazi.com"
    pages = 0

    while pages < max_pages:
        # Construct page URL
        current_url = start_url
        if pages > 0:
            if "?" in start_url:
                # Search page: ?keyWord=... -> ?keyWord=...&page=2
                current_url = f"{start_url}&page={pages + 1}"
            else:
                # City/Model page: /bj/tesla/ -> /bj/tesla/p2/
                if not current_url.endswith("/"):
                    current_url += "/"
                current_url = f"{current_url}p{pages + 1}/"
        
        print(f"Fetching page {pages + 1}: {current_url}")
        try:
            html = _get_html(current_url)
        except Exception as e:
            print(f"Failed to fetch {current_url}: {e}")
            break
            
        found_any = False
        for item in parse_listing_page(html, base_url):
            yield item
            found_any = True
            
        if not found_any:
            # If no items on page, stop
            print(f"No more items found on page {pages + 1}")
            break
            
        pages += 1
        if pages < max_pages:
            time.sleep(2) # be nice
