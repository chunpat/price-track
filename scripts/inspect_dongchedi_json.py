import json
from bs4 import BeautifulSoup

def inspect_json():
    with open("dongchedi_test.html", "r", encoding="utf-8") as f:
        html = f.read()
    
    soup = BeautifulSoup(html, "lxml")
    script_tag = soup.find("script", id="__NEXT_DATA__")
    if not script_tag:
        print("No __NEXT_DATA__ tag found")
        return
        
    data = json.loads(script_tag.string)
    
    # Recursively find search_result
    def find_key(obj, key):
        if isinstance(obj, dict):
            if key in obj:
                return obj[key]
            for v in obj.values():
                res = find_key(v, key)
                if res: return res
        elif isinstance(obj, list):
            for item in obj:
                res = find_key(item, key)
                if res: return res
        return None

    def find_all_cars(obj):
        cars = []
        if isinstance(obj, dict):
            if "car_name" in obj:
                cars.append(obj)
            for v in obj.values():
                cars.extend(find_all_cars(v))
        elif isinstance(obj, list):
            for item in obj:
                cars.extend(find_all_cars(item))
        return cars

    all_found = find_all_cars(data)
    for car in all_found[:10]:
        print(f"Car: {car.get('series_name')} {car.get('car_name')} - Price: {car.get('sh_price')}")

if __name__ == "__main__":
    inspect_json()
