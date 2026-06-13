import requests, os
API='http://localhost:8002/api/products/?limit=200'
resp=requests.get(API, timeout=5)
resp.raise_for_status()
items = resp.json().get('results') if isinstance(resp.json(), dict) else resp.json()
ASSET_DIR='frontend/static/images'
mapping_keys = {
    'phone x':'/static/images/phone-x.jpg',
    'smartphone x':'/static/images/smartphone-x.jpg',
    'running shoes':'/static/images/running-shoes.jpg',
    'classic white t-shirt':'/static/images/classic-white-tshirt.jpg',
    'noise cancelling headphones':'/static/images/noise-cancelling-headphones.jpg',
    'clean code':'/static/images/clean-code.jpg',
    'the pragmatic programmer':'/static/images/the-pragmatic-programmer.jpg',
    'running-shoes':'/static/images/running-shoes.jpg',
    'classic-white-t-shirt':'/static/images/classic-white-tshirt.jpg',
    'smartphone-x':'/static/images/smartphone-x.jpg',
    'noise-cancelling-headphones':'/static/images/noise-cancelling-headphones.jpg',
    'clean-code':'/static/images/clean-code.jpg',
    'the-pragmatic-programmer':'/static/images/the-pragmatic-programmer.jpg',
}
id_map = {
    'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa':'/static/images/phone-x.jpg',
    '8c64f344-4bc3-458c-b8ad-f8e6eb01a4c8':'/static/images/smartphone-x.jpg',
}
print('Found', len(items) if items else 0, 'products')
for p in items:
    name = (p.get('name') or '').lower()
    slug = (p.get('slug') or '').lower()
    pid = str(p.get('id'))
    chosen = None
    if pid in id_map:
        chosen = id_map[pid]
    elif name in mapping_keys:
        chosen = mapping_keys[name]
    elif slug in mapping_keys:
        chosen = mapping_keys[slug]
    else:
        chosen = '(fallback unsplash)'
    local_path = None
    if chosen.startswith('/static/'):
        local_path = os.path.join('frontend', chosen.lstrip('/'))
        exists = os.path.exists(local_path)
    else:
        exists = False
    print(f"{p.get('name')} (id={pid}) -> {chosen}  local_exists={exists}")
