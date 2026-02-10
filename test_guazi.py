import requests
from bs4 import BeautifulSoup
import json
import re

def test_fetch():
    url = "https://www.guazi.com/bj/buy/tesila/"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
        "Referer": "https://www.guazi.com/",
    }
    
    print(f"Fetching {url}...")
    resp = requests.get(url, headers=headers)
    print(f"Status: {resp.status_code}")
    print(f"Length: {len(resp.text)}")
    
    with open("guazi_desktop_test.html", "w") as f:
        f.write(resp.text)
        
    if "car-item" in resp.text:
        print("Found car-item!")
    elif "next-f" in resp.text:
        print("Found Next.js data!")
    else:
        print("Neither found. Possible block or skeleton.")

if __name__ == "__main__":
    test_fetch()
