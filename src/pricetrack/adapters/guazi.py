from __future__ import annotations

import re
import time
from datetime import datetime, timezone
from typing import Iterable
from urllib.parse import urljoin, urlparse, quote

import requests
from bs4 import BeautifulSoup

from ..settings import settings

DETAIL_URL_RE = re.compile(r"/(?:car-detail|buy)/\w*\d+\.html?")
PRICE_RE = re.compile(r"(\d+(?:\.\d+)?)\s*万")
MILEAGE_RE = re.compile(r"(\d+(?:\.\d+)?)\s*万(?:公里)?")

# PUA characters removal for font-encrypted text (similar to Dongchedi)
PUA_RE = re.compile(r"[\ue000-\uf8ff]")


def clean_text(text: str) -> str:
    """清理特殊字符，尤其是处理字体加密产生的 PUA 字符"""
    if not text:
        return ""
    # 移除 PUA 字符
    text = PUA_RE.sub("", text)
    return text.strip()


def resolve_search_url(keyword: str) -> list[dict]:
    """瓜子二手车智能解析"""
    # 瓜子对关键词搜索比较友好，直接返回搜索页即可，或者解析面包屑中的车系
    url = f"https://www.guazi.com/bj/search/?q={quote(keyword)}"
    html = _get_html(url)
    if not html:
        return [{"title": f"搜索: {keyword}", "url": f"/bj/search/?q={quote(keyword)}"}]
        
    soup = BeautifulSoup(html, "html.parser")
    results = []
    seen_urls = set()
    
    # 1. 尝试从脚本数据(面包屑)中提取分类 (SSR数据中包含)
    # 示例: {"name":"北京特斯拉二手车","href":"/bj/tesila/"}
    scripts = soup.find_all("script")
    for script in scripts:
        script_content = script.text
        if "breadcrumbs" in script_content:
            # 简单正则搜索链接模式
            matches = re.findall(r'\{"name":"([^"]+?)","href":"(/bj/[^"]+?/)"\}', script_content)
            for name, href in matches:
                # 过滤掉通用词，保留包含关键字的
                if keyword in name and href not in seen_urls:
                    results.append({"title": f"分类: {name}", "url": href})
                    seen_urls.add(href)

    # 2. 查找页面中的链接 (包含热门品牌、车系等)
    # 常见类名: hot-recommend-item__link, hot-recommend-item
    tags = soup.select(".hot-recommend-item a, .hot-recommend-item__link, a[href^='/bj/']")
    for tag in tags:
        href = tag.get("href", "")
        text = tag.get_text(strip=True)
        
        if not href.startswith("/bj/"):
            continue
        
        parts = [p for p in href.split("/") if p]
        if len(parts) > 3: # 超过3层通常是具体车源页面
            continue
        
        if href in seen_urls:
            continue
            
        if (keyword in text or text in keyword) and text:
            results.append({"title": f"分类: {text}", "url": href})
            seen_urls.add(href)

    if not results:
        results.append({"title": f"搜索: {keyword}", "url": f"/bj/search/?q={quote(keyword)}"})
        
    return results[:5]


def _get_html(url: str) -> str:
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Referer": "https://www.guazi.com/",
    }
    resp = requests.get(url, headers=headers, timeout=settings.request_timeout)
    resp.raise_for_status()
    # 强制使用 utf-8 编码，防止中文乱码
    resp.encoding = "utf-8"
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
        link_tag = item.find("a", class_="car-item-info-title")
        if not link_tag:
            # try finding any a with href /car-detail/
            link_tag = item.select_one('a[href*="/car-detail/"]')
        
        if not link_tag:
            continue
            
        href = link_tag.get("href")
        url = urljoin(base_url, href)
        title = clean_text(link_tag.get_text(strip=True))
        
        # ID: /car-detail/c162737393239913.html -> c162737393239913
        external_id = href.rstrip("/").split("/")[-1].replace(".html", "").replace(".htm", "")
        
        # Details (2025年 | 0.48万公里 | 南宁)
        desc_tag = item.find("div", class_="car-item-info-desc")
        desc_text = clean_text(desc_tag.get_text(strip=True)) if desc_tag else ""
        
        mileage_km = None
        location_text = None
        if desc_text:
            parts = [p.strip() for p in desc_text.split("|")]
            for p in parts:
                if "公里" in p:
                    # e.g., "0.48万公里" or "100公里"
                    m_match = re.search(r"(\d+(?:\.\d+)?)", p)
                    if m_match:
                        val = float(m_match.group(1))
                        if "万" in p:
                            mileage_km = int(val * 10000)
                        else:
                            mileage_km = int(val)
                elif any(c.isalpha() or '\u4e00' <= c <= '\u9fff' for c in p) and "年" not in p:
                    location_text = p

        # Price extraction: try multiple strategies
        price_cny = None
        
        # Strategy 1: Known classes
        price_val_tag = item.select_one(".car-item-info-price-value, .car-item__info-price-value, .car-item-info-price-num, .price-num, .price, .car-price")
        if price_val_tag:
            try:
                # Extract number, handle "12.5万" or "12.5"
                text = clean_text(price_val_tag.get_text(strip=True))
                # Check for unit in siblings or parent
                unit_text = ""
                unit_tag = item.select_one(".car-item-info-price-unit, .car-item__info-price-unit")
                if unit_tag:
                    unit_text = unit_tag.get_text(strip=True)
                
                m = re.search(r"(\d+(?:\.\d+)?)", text)
                if m:
                    val = float(m.group(1))
                    if "万" in unit_text or "万" in text:
                        price_cny = int(val * 10000)
                    else:
                        price_cny = int(val)
            except (ValueError, TypeError):
                pass
        
        # Strategy 2: Search for any tag that looks like a price container
        if price_cny is None:
            # Guazi often puts price in a div with "price" in class
            price_container = item.find(class_=re.compile("price", re.I))
            if price_container:
                text = clean_text(price_container.get_text(strip=True))
                # Look for "XX.X万" or just "XX.X"
                m = re.search(r"(\d+(?:\.\d+)?)\s*万?", text)
                if m:
                    price_cny = int(float(m.group(1)) * 10000)

        # Strategy 3: Global search for "XX.X万" in the whole item text, 
        # but exclude the mileage part (which is usually followed by "公里")
        if price_cny is None:
            # Get all text
            all_text = clean_text(item.get_text(" ", strip=True))
            # Find all numbers with "万" that are NOT followed by "公里"
            # Use negative lookahead to avoid mileage
            matches = list(re.finditer(r"(\d+(?:\.\d+)?)\s*万(?!公里)", all_text))
            if not matches:
                # If everything has "公里", just take the one that's most likely a price (largest number)
                matches = list(re.finditer(r"(\d+(?:\.\d+)?)\s*万", all_text))
                
            for match in matches:
                try:
                    val = int(float(match.group(1)) * 10000)
                    # Heuristic: Price is usually larger than 10000 CNY (1万) for Teslas
                    # and usually comes in a specific spot.
                    if price_cny is None or val > price_cny:
                         price_cny = val
                except (ValueError, TypeError):
                    continue
        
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
