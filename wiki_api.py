"""
三体Wiki MediaWiki API 封装

提供: 词条列表获取、页面内容获取、分类获取、文件列表获取
"""
import json
import sys
import time
import urllib.parse
import urllib.request

# Windows 终端强制 UTF-8
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

from config import API, WIKI_BASE, BATCH_SIZE, REQUEST_DELAY, MAX_RETRIES, TIMEOUT, USER_AGENT


def _api_get(params: dict) -> dict:
    """发送 GET 请求到 MediaWiki API，带重试"""
    params["format"] = "json"
    url = f"{API}?{urllib.parse.urlencode(params)}"

    for attempt in range(MAX_RETRIES):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": USER_AGENT,
                "Accept": "application/json",
                "Accept-Language": "zh-CN,zh;q=0.9",
            })
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as e:
            if attempt < MAX_RETRIES - 1:
                wait = (attempt + 1) * 2
                print(f"  [!] 请求失败，{wait}s 后重试 ({attempt+1}/{MAX_RETRIES}): {e}")
                time.sleep(wait)
            else:
                raise


def fetch_all_page_titles() -> list[dict]:
    """
    获取所有主命名空间的词条标题列表。
    返回: [{"pageid": 123, "title": "xxx"}, ...]
    """
    pages = []
    continue_param = ""

    print("[*] 获取全站词条列表...")
    while True:
        params = {
            "action": "query",
            "list": "allpages",
            "aplimit": "500",
            "apnamespace": "0",
            "apfilterredir": "nonredirects",
        }
        if continue_param:
            params["apcontinue"] = continue_param

        data = _api_get(params)
        batch = data.get("query", {}).get("allpages", [])
        pages.extend({"pageid": p["pageid"], "title": p["title"]} for p in batch)

        cont = data.get("continue", {})
        if cont.get("apcontinue"):
            continue_param = cont["apcontinue"]
            time.sleep(0.1)
        else:
            break

    print(f"  [+] 共 {len(pages)} 个词条")
    return pages


def fetch_pages_batch(pageids: list[int]) -> dict[int, dict]:
    """
    批量获取页面完整内容。
    pageids: 页面 ID 列表（最多 BATCH_SIZE 个）
    返回: {pageid: {"title", "wikitext", "html", "categories", "revision_id", ...}}
    """
    params = {
        "action": "query",
        "pageids": "|".join(str(pid) for pid in pageids),
        "prop": "revisions|categories|info",
        "rvslots": "main",
        "rvprop": "content|ids|timestamp",
        "cllimit": "50",
        "inprop": "displaytitle|url",
    }

    data = _api_get(params)
    result = {}

    for pid, info in data.get("query", {}).get("pages", {}).items():
        pid = int(pid)
        revisions = info.get("revisions", [])
        wikitext = ""
        revision_id = 0
        timestamp = ""

        if revisions:
            rev = revisions[0]
            wikitext = rev.get("slots", {}).get("main", {}).get("*", "") or rev.get("*", "")
            revision_id = rev.get("revid", 0)
            timestamp = rev.get("timestamp", "")

        categories = [
            c["title"].replace("Category:", "").replace("分类:", "")
            for c in info.get("categories", [])
        ]

        result[pid] = {
            "pageid": pid,
            "title": info.get("title", ""),
            "displaytitle": info.get("displaytitle", ""),
            "wikitext": wikitext,
            "revision_id": revision_id,
            "timestamp": timestamp,
            "categories": categories,
            "url": info.get("fullurl", f"{WIKI_BASE}/wiki/{urllib.parse.quote(info.get('title', ''))}"),
            "length": info.get("length", 0),
        }

    return result


def fetch_page_html(pageids: list[int]) -> dict[int, str]:
    """
    批量获取页面的 HTML 渲染版本（通过 parse API）。
    注意：parse API 不支持批量，逐个获取。
    """
    result = {}
    for pid in pageids:
        try:
            params = {
                "action": "parse",
                "pageid": str(pid),
                "prop": "text",
                "disablelimitreport": "1",
            }
            data = _api_get(params)
            html = data.get("parse", {}).get("text", {}).get("*", "")
            result[pid] = html
            time.sleep(REQUEST_DELAY)
        except Exception as e:
            print(f"  [!] 获取页面 {pid} HTML 失败: {e}")
            result[pid] = ""
    return result


def fetch_all_images() -> list[dict]:
    """
    获取全站文件列表（图片等）。
    返回: [{"name": "xxx.png", "url": "...", "timestamp": "..."}, ...]
    """
    images = []
    continue_param = ""

    print("[*] 获取全站文件列表...")
    while True:
        params = {
            "action": "query",
            "list": "allimages",
            "ailimit": "500",
            "aiprop": "url|timestamp",
        }
        if continue_param:
            params["aicontinue"] = continue_param

        data = _api_get(params)
        batch = data.get("query", {}).get("allimages", [])
        images.extend({
            "name": img["name"],
            "url": img.get("url", ""),
            "timestamp": img.get("timestamp", ""),
        } for img in batch)

        cont = data.get("continue", {})
        if cont.get("aicontinue"):
            continue_param = cont["aicontinue"]
            time.sleep(0.1)
        else:
            break

    print(f"  [+] 共 {len(images)} 个文件")
    return images
