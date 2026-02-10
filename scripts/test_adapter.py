
import sys
import os

# Add src to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

from pricetrack.adapters import dongchedi

def test_search():
    keyword = "小米SU7"
    # 直接使用已知有效的小米品牌 URL 进行测试
    url = "https://www.dongchedi.com/usedcar/x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-535"
    print(f"Searching for: {keyword} (Using Brand URL)")
    print(f"URL: {url}")
    
    html = dongchedi._get_html(url)
    print(f"HTML length: {len(html)}")
    
    count = 0
    for item in dongchedi.parse_listing_page(html, "https://www.dongchedi.com"):
        print("-" * 20)
        print(f"Title: {item['title']}")
        print(f"Price: {item['price_cny'] / 10000 if item['price_cny'] else 'N/A'}万")
        print(f"Mileage: {item['mileage_km']} km")
        print(f"Location: {item['location_text']}")
        print(f"URL: {item['url']}")
        count += 1
        if count >= 5:
            break
    
    if count == 0:
        print("No cars found!")
    else:
        print(f"\nDone. Found {count} items (truncated).")

if __name__ == "__main__":
    test_search()
