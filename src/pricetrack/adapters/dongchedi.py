from __future__ import annotations

import re
import time
from datetime import datetime, timezone
from typing import Iterable, Optional
from urllib.parse import urljoin, quote

import requests
from bs4 import BeautifulSoup

from ..settings import settings

# 懂车帝价格与里程正则
PRICE_RE = re.compile(r"(\d+(?:\.\d+)?)\s*万")
MILEAGE_RE = re.compile(r"(\d+(?:\.\d+)?)\s*万(?:公里)?")

def get_search_url(keyword: str, page: int = 1) -> str:
    # 懂车帝搜索 URL
    url = f"https://www.dongchedi.com/usedcar/x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x?keyword={quote(keyword)}"
    if page > 1:
        url += f"&page={page}"
    return url

def resolve_search_url(keyword: str) -> list[dict]:
    """智能解析搜索关键词对应的品牌或车系页面"""
    url = get_search_url(keyword)
    html = _get_html(url)
    soup = BeautifulSoup(html, "lxml")
    
    results = []
    
    # 由于懂车帝的搜索结果很杂，通过关键词匹配常见的品牌/车系链接模式
    # 如果是小米，通常会有 brand-535
    brand_links = soup.find_all("a", href=re.compile(r"all-brand-\d+"))
    for a in brand_links:
        title = a.get_text(strip=True)
        href = a.get("href")
        if href and title:
            results.append({"title": f"品牌: {title}", "url": href})
            
    series_links = soup.find_all("a", href=re.compile(r"all-series-\d+"))
    for a in series_links:
        title = a.get_text(strip=True)
        href = a.get("href")
        if href and title:
            results.append({"title": f"车系: {title}", "url": href})

    if not results:
        # Fallback to keyword search itself
        results.append({"title": f"关键词搜索: {keyword}", "url": f"/usedcar/all?keyword={quote(keyword)}"})
    
    # 去重
    seen = set()
    unique_results = []
    for r in results:
        if r["url"] not in seen:
            seen.add(r["url"])
            unique_results.append(r)
            
    return unique_results[:5]

def _get_html(url: str) -> str:
    # 关键：使用 Baiduspider UA 触发懂车帝的 SSR 模式
    headers = {
        "User-Agent": "Mozilla/5.0 (compatible; Baiduspider/2.0; +http://www.baidu.com/search/spider.html)",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    }
    resp = requests.get(url, headers=headers, timeout=settings.request_timeout)
    resp.raise_for_status()
    resp.encoding = 'utf-8'
    return resp.text

def parse_listing_page(html: str, base_url: str) -> Iterable[dict]:
    soup = BeautifulSoup(html, "lxml")
    cards = soup.find_all("a", class_=re.compile(r"usedcar-card_card"))
    now = datetime.now(timezone.utc)

    for card in cards:
        try:
            href = card.get("href", "")
            if not href: continue
            full_url = urljoin("https://www.dongchedi.com", href)
            
            id_match = re.search(r"/usedcar/(\d+)\.html", href)
            external_id = id_match.group(1) if id_match else href.split("/")[-1].replace(".html", "")

            title_tag = card.find(class_=re.compile(r"line-1"))
            title = title_tag.get_text(strip=True) if title_tag else "未知车型"
            
            price_tag = card.find(class_=re.compile(r"price|tw-text-color-red-500"))
            price_cny = None
            if price_tag:
                # 过滤 PUA 字符
                price_raw = re.sub(r'[\ue000-\uf8ff]', '', price_tag.get_text())
                pm = PRICE_RE.search(price_raw)
                if pm:
                    price_cny = int(float(pm.group(1)) * 10000)

            # 详情提取：年份 | 里程 | 城市
            # 常见类名：line-2 或 tw-text-color-gray-800
            info_tags = card.find_all(class_=re.compile(r"line-2|text-color-gray-800"))
            mileage_km = None
            location_text = None
            
            for info in info_tags:
                txt = re.sub(r'[\ue000-\uf8ff]', '', info.get_text())
                # 如果包含“公里”，则是里程
                mm = MILEAGE_RE.search(txt)
                if mm and "公里" in txt:
                    mileage_km = int(float(mm.group(1)) * 10000)
                
                # 尝试解析带 "|" 或 "/" 的组合字符串
                parts = [p.strip() for p in re.split(r'[|/]', txt)]
                for p in parts:
                    if "公里" in p:
                        mmm = MILEAGE_RE.search(p)
                        if mmm: mileage_km = int(float(mmm.group(1)) * 10000)
                    elif "年" not in p and len(p) < 10: # 可能是城市
                        location_text = p

                if not location_text and "·" in txt:
                    location_text = txt.split("·")[-1].strip()

            yield {
                "external_id": external_id,
                "url": full_url,
                "title": title,
                "price_cny": price_cny,
                "mileage_km": mileage_km,
                "location_text": location_text,
                "raw_json": {
                    "source": "dongchedi",
                    "crawled_at": now.isoformat()
                }
            }
        except Exception:
            continue

def crawl(start_url: str, max_pages: Optional[int] = None) -> Iterable[dict]:
    max_pages = max_pages or settings.max_pages
    pages = 0
    
    # Ensure start_url is absolute
    if not start_url.startswith("http"):
        base = "https://www.dongchedi.com"
        current_url = urljoin(base, start_url)
    else:
        current_url = start_url

    while pages < max_pages:
        try:
            print(f"Crawling Dongchedi: {current_url}")
            html = _get_html(current_url)
            found = False
            for item in parse_listing_page(html, "https://www.dongchedi.com"):
                yield item
                found = True
            
            if not found:
                print("No more items found on this page.")
                break
                
            pages += 1
            if pages >= max_pages:
                break

            # Handle pagination
            # For keyword search: ?keyword=xxx&page=2
            # For brand search: /usedcar/all-brand-535-page-2/
            if "keyword=" in current_url:
                if "page=" in current_url:
                    current_url = re.sub(r"page=\d+", f"page={pages + 1}", current_url)
                else:
                    current_url += f"&page={pages + 1}"
            else:
                # Brand/Series page style: /usedcar/all-brand-535/ -> /usedcar/all-brand-535-page-2/
                # Check if it already has -page-N
                if "-page-" in current_url:
                    current_url = re.sub(r"-page-\d+", f"-page-{pages + 1}", current_url)
                else:
                    # Insert -page-N before the last slash or at the end
                    clean_url = current_url.rstrip("/")
                    current_url = f"{clean_url}-page-{pages + 1}/"
                
            time.sleep(2)  # Avoid being too fast
        except Exception as e:
            print(f"Error crawling {current_url}: {e}")
            break
