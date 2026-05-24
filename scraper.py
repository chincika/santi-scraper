"""
三体Wiki全站镜像爬虫 - 主程序

用法:
    python scraper.py              # 全量爬取
    python scraper.py --incremental  # 增量更新（只更新有变化的页面）
    python scraper.py --media      # 下载媒体文件
    python scraper.py --export-md  # 导出 Markdown

存储方案:
    data/pages/{pageid}.json   - 每个词条的完整数据
    data/media/{filename}      - 图片等媒体文件
    data/state.db              - SQLite 增量更新状态
"""
import json
import os
import sqlite3
import sys
import time
from datetime import datetime, timezone

# Windows 终端强制 UTF-8
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

from config import (
    BATCH_SIZE, DATA_DIR, PAGES_DIR, MEDIA_DIR, MD_DIR, STATE_DB,
    REQUEST_DELAY, WIKI_BASE,
)
from wiki_api import (
    fetch_all_page_titles, fetch_pages_batch, fetch_page_html, fetch_all_images,
)


# ─── SQLite 状态管理 ────────────────────────────────────────────

def init_state_db():
    """初始化状态数据库"""
    os.makedirs(DATA_DIR, exist_ok=True)
    conn = sqlite3.connect(STATE_DB)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS pages (
            pageid INTEGER PRIMARY KEY,
            title TEXT NOT NULL,
            revision_id INTEGER DEFAULT 0,
            updated_at TEXT
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS media (
            name TEXT PRIMARY KEY,
            timestamp TEXT,
            downloaded_at TEXT
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS meta (
            key TEXT PRIMARY KEY,
            value TEXT
        )
    """)
    conn.commit()
    return conn


def get_cached_revision(conn, pageid: int) -> int:
    """获取已缓存的 revision_id，若未缓存返回 0"""
    row = conn.execute("SELECT revision_id FROM pages WHERE pageid = ?", (pageid,)).fetchone()
    return row[0] if row else 0


def update_page_state(conn, pageid: int, title: str, revision_id: int):
    """更新页面状态"""
    conn.execute(
        "INSERT OR REPLACE INTO pages (pageid, title, revision_id, updated_at) VALUES (?, ?, ?, ?)",
        (pageid, title, revision_id, datetime.now(timezone.utc).isoformat())
    )
    conn.commit()


def get_changed_pages(conn, all_pages: list[dict]) -> list[int]:
    """
    对比本地缓存，找出有变化的页面 ID。
    新页面或 revision_id 不同的页面视为有变化。
    """
    changed = []
    for p in all_pages:
        cached_rev = get_cached_revision(conn, p["pageid"])
        if cached_rev == 0:
            changed.append(p["pageid"])
    return changed


# ─── 页面保存 ────────────────────────────────────────────────────

def save_page(page_data: dict):
    """保存单个页面为 JSON 文件"""
    os.makedirs(PAGES_DIR, exist_ok=True)
    filepath = os.path.join(PAGES_DIR, f"{page_data['pageid']}.json")
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(page_data, f, ensure_ascii=False, indent=2)


# ─── 爬取流程 ────────────────────────────────────────────────────

def scrape_full(conn, pages: list[dict]):
    """全量爬取所有词条"""
    total = len(pages)
    batches = [pages[i:i + BATCH_SIZE] for i in range(0, total, BATCH_SIZE)]

    new_count = 0
    updated_count = 0

    for bi, batch in enumerate(batches):
        pids = [p["pageid"] for p in batch]
        print(f"\r  [{bi+1}/{len(batches)}] 获取 {len(pids)} 个页面内容...", end="")
        sys.stdout.flush()

        try:
            page_dict = fetch_pages_batch(pids)
        except Exception as e:
            print(f"\n  [X] 批次失败: {e}")
            time.sleep(5)
            continue

        for pid, data in page_dict.items():
            save_page(data)
            existing = get_cached_revision(conn, pid)
            if existing == 0:
                new_count += 1
            elif existing != data["revision_id"]:
                updated_count += 1
            update_page_state(conn, pid, data["title"], data["revision_id"])

        time.sleep(REQUEST_DELAY)

    print(f"\n[+] 全量爬取完成: 新增 {new_count}, 更新 {updated_count}, 共 {total} 词条")


def scrape_incremental(conn, pages: list[dict]):
    """
    增量更新: 先用 API 获取最新 revision_id 做对比，
    只拉取变化的页面。
    """
    total = len(pages)
    changed_pids = []
    unchanged = 0

    print("[*] 对比本地缓存，检测变化...")
    batches = [pages[i:i + BATCH_SIZE] for i in range(0, total, BATCH_SIZE)]

    for bi, batch in enumerate(batches):
        pids = [p["pageid"] for p in batch]
        print(f"\r  检测第 {bi+1}/{len(batches)} 批 ({len(pids)} 页)...", end="")
        sys.stdout.flush()

        try:
            page_dict = fetch_pages_batch(pids)
        except Exception as e:
            print(f"\n  [!] 检测批次失败: {e}")
            time.sleep(5)
            continue

        for pid, data in page_dict.items():
            cached_rev = get_cached_revision(conn, pid)
            if cached_rev == 0 or cached_rev != data["revision_id"]:
                changed_pids.append(pid)
            else:
                unchanged += 1

        time.sleep(REQUEST_DELAY)

    print(f"\n  变化: {len(changed_pids)} 个, 未变化: {unchanged}")

    if not changed_pids:
        print("[+] 所有词条已是最新，无需更新。")
        return

    # 只对变化的页面重新拉取并保存
    changed_batches = [changed_pids[i:i + BATCH_SIZE] for i in range(0, len(changed_pids), BATCH_SIZE)]
    for bi, batch in enumerate(changed_batches):
        print(f"\r  [{bi+1}/{len(changed_batches)}] 更新 {len(batch)} 页...", end="")
        sys.stdout.flush()

        try:
            page_dict = fetch_pages_batch(batch)
        except Exception as e:
            print(f"\n  [X] 批次失败: {e}")
            continue

        for pid, data in page_dict.items():
            save_page(data)
            update_page_state(conn, pid, data["title"], data["revision_id"])

        time.sleep(REQUEST_DELAY)

    print(f"\n[+] 增量更新完成: {len(changed_pids)} 个页面已更新")


# ─── 媒体文件下载 ──────────────────────────────────────────────────

def download_media(conn):
    """下载全站媒体文件"""
    import urllib.request as req_lib

    images = fetch_all_images()
    os.makedirs(MEDIA_DIR, exist_ok=True)

    downloaded = 0
    skipped = 0

    for img in images:
        filename = img["name"].replace("/", "_")
        filepath = os.path.join(MEDIA_DIR, filename)

        # 检查是否已下载且未变化
        row = conn.execute("SELECT timestamp FROM media WHERE name = ?", (filename,)).fetchone()
        if row and row[0] == img["timestamp"] and os.path.exists(filepath):
            skipped += 1
            continue

        try:
            req = req_lib.Request(img["url"], headers={"User-Agent": "Mozilla/5.0"})
            with req_lib.urlopen(req, timeout=60) as resp:
                with open(filepath, "wb") as f:
                    f.write(resp.read())

            conn.execute(
                "INSERT OR REPLACE INTO media (name, timestamp, downloaded_at) VALUES (?, ?, ?)",
                (filename, img["timestamp"], datetime.now(timezone.utc).isoformat())
            )
            conn.commit()
            downloaded += 1
            print(f"\r  [{downloaded}/{len(images)}] 下载媒体文件...", end="")
            time.sleep(0.1)
        except Exception as e:
            print(f"\n  [!] 下载失败 {filename}: {e}")

    print(f"\n[+] 媒体下载完成: 下载 {downloaded}, 跳过 {skipped}")


# ─── Markdown 导出 ─────────────────────────────────────────────────

def export_markdown(conn):
    """将所有词条导出为 Markdown 文件"""
    os.makedirs(MD_DIR, exist_ok=True)

    rows = conn.execute("SELECT pageid, title FROM pages").fetchall()
    total = len(rows)

    for i, (pageid, title) in enumerate(rows):
        json_path = os.path.join(PAGES_DIR, f"{pageid}.json")
        if not os.path.exists(json_path):
            print(f"\r  [!] 跳过 {title}: JSON 不存在", end="")
            continue

        with open(json_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        md_lines = [
            f"# {data['title']}",
            "",
            f"> 来源: {data['url']}",
            f"> 分类: {', '.join(data.get('categories', [])) or '无'}",
            f"> 最后更新: {data.get('timestamp', '')}",
            "",
            "---",
            "",
            "## 正文 (WikiText)",
            "",
            "```mediawiki",
            data.get("wikitext", ""),
            "```",
            "",
            "---",
            "",
            "*由 santi-scraper 自动生成*",
        ]

        safe_title = f"{pageid}_{title.replace('/', '_')}"
        md_path = os.path.join(MD_DIR, f"{safe_title}.md")
        with open(md_path, "w", encoding="utf-8") as f:
            f.write("\n".join(md_lines))

        print(f"\r  [{i+1}/{total}] 导出 Markdown...", end="")

    print(f"\n[+] Markdown 导出完成: {total} 个文件 -> {MD_DIR}/")


# ─── 索引生成 ──────────────────────────────────────────────────────

def generate_index(conn):
    """生成全局索引 JSON（优先扫描 pages 目录，回退到 state.db）"""
    items = []

    # 首选：扫描 data/pages/ 目录的所有 JSON 文件
    pages_dir = os.path.join(DATA_DIR, "pages")
    if os.path.isdir(pages_dir):
        for fname in os.listdir(pages_dir):
            if fname.endswith(".json"):
                fpath = os.path.join(pages_dir, fname)
                try:
                    with open(fpath, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    items.append({"pageid": data["pageid"], "title": data["title"]})
                except Exception:
                    pass

    # 回退：用 state.db
    if not items and conn:
        rows = conn.execute("SELECT pageid, title FROM pages ORDER BY title").fetchall()
        items = [{"pageid": r[0], "title": r[1]} for r in rows]

    items.sort(key=lambda x: x["title"])

    index = {
        "generated": datetime.now(timezone.utc).isoformat(),
        "total": len(items),
        "source": WIKI_BASE,
        "items": items,
    }
    filepath = os.path.join(DATA_DIR, "index.json")
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False, indent=2)
    print(f"[*] 索引已生成: {filepath} ({len(items)} 条)")


# ─── 入口 ──────────────────────────────────────────────────────────

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--full"

    conn = init_state_db()
    print(f"  ThreeBody Wiki Mirror v2.0")
    print(f"  模式: {mode}")
    print(f"  站点: {WIKI_BASE}")
    print()

    if mode in ("--full", "--incremental"):
        pages = fetch_all_page_titles()
        if mode == "--full":
            scrape_full(conn, pages)
        else:
            scrape_incremental(conn, pages)
        generate_index(conn)

    elif mode == "--media":
        download_media(conn)

    elif mode == "--export-md":
        export_markdown(conn)

    else:
        print(f"未知模式: {mode}")
        print("用法: python scraper.py [--full|--incremental|--media|--export-md]")

    conn.close()
    print("\n[+] 完成。")


if __name__ == "__main__":
    main()
