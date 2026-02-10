import requests
import sys

keyword = sys.argv[1] if len(sys.argv) > 1 else "小米su7"
url = f"https://www.dongchedi.com/search?keyword={keyword}&type=usedcar"
headers = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
}

print(f"Fetching {url}...")
resp = requests.get(url, headers=headers, timeout=10)
print(f"Status: {resp.status_code}")
content = resp.text
if "小米" in content:
    print("Keyword '小米' found in response!")
else:
    print("Keyword '小米' NOT found.")

with open("search_test.html", "w") as f:
    f.write(content)
