"""测试三体wiki API连通性"""
import json, urllib.request

url = 'https://santi.huijiwiki.com/api.php?action=query&list=allpages&aplimit=5&format=json'
headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
    'Accept': 'application/json',
    'Accept-Language': 'zh-CN,zh;q=0.9',
}
req = urllib.request.Request(url, headers=headers)
try:
    resp = urllib.request.urlopen(req, timeout=15)
    data = json.loads(resp.read())
    pages = data.get('query', {}).get('allpages', [])
    print(f'OK: {len(pages)} pages')
    for p in pages:
        print(f'  {p["title"]}')
except Exception as e:
    print(f'FAIL: {e}')
    if hasattr(e, 'fp'):
        body = e.fp.read(500) if e.fp else b''
        print(body.decode('utf-8', errors='replace'))
