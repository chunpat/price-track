import requests
import json
import re

url = "https://www.dongchedi.com/usedcar/x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x"
headers = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"}
resp = requests.get(url, headers=headers)
match = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', resp.text)
if match:
    data = json.loads(match.group(1))
    props = data.get('props', {})
    page_props = props.get('pageProps', {})
    
    def print_keys(d, prefix=""):
        if isinstance(d, dict):
            for k, v in d.items():
                print(f"{prefix}{k}")
                if k in ['data', 'pageProps', 'initialState', 'search']:
                    print_keys(v, prefix + "  ")

    print_keys(props)
