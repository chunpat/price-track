from __future__ import annotations
from typing import Protocol, Iterable, Optional
from . import guazi, dongchedi

class Adapter(Protocol):
    def crawl(self, start_url: str, max_pages: Optional[int] = None) -> Iterable[dict]: ...
    def parse_listing_page(self, html: str, base_url: str) -> Iterable[dict]: ...
    def _get_html(self, url: str) -> str: ...

def get_adapter(platform_code: str):
    if platform_code == "guazi":
        return guazi
    if platform_code == "dongchedi":
        return dongchedi
    return guazi # default
