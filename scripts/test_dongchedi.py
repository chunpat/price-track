
from src.pricetrack.adapters import dongchedi
import json

def test_dongchedi():
    keyword = "小米su7"
    url = dongchedi.get_search_url(keyword)
    print(f"Testing URL: {url}")
    
    html = dongchedi._get_html(url)
    with open("dongchedi_test.html", "w", encoding="utf-8") as f:
        f.write(html)
    print("Saved HTML to dongchedi_test.html")
    
    # Try fetching and parsing
    listings = list(dongchedi.crawl(url, max_pages=1))
    print(f"Found {len(listings)} listings")
    if listings:
        print("First listing example:")
        print(json.dumps(listings[0], indent=2, ensure_ascii=False))

if __name__ == "__main__":
    test_dongchedi()
