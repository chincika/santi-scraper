# 三体Wiki 全站镜像爬虫

从 [三体灰机wiki](https://santi.huijiwiki.com) 爬取全站词条内容，支持增量更新和定期同步。

## 功能

- **全量爬取** — 获取所有词条的完整 Wikitext 原文、分类、元数据
- **增量更新** — 通过 `revision_id` 对比，只下载变更的页面
- **媒体下载** — 下载全站图片等媒体文件
- **Markdown 导出** — 将词条导出为可读 Markdown 文件
- **SQLite 状态追踪** — 持久化记录每个页面的版本，支撑增量

## 安装

```bash
cd santi-scraper
# 仅需 Python 3.8+，无额外依赖
```

## 用法

```bash
# 全量爬取（首次使用）
python scraper.py

# 增量更新（只拉取变化页面，日常使用）
python scraper.py --incremental

# 下载全站媒体文件
python scraper.py --media

# 导出 Markdown
python scraper.py --export-md
```

## 输出结构

```
data/
├── pages/            # 每个词条一个 JSON 文件
│   ├── 1.json        # 格式: {pageid, title, wikitext, categories, revision_id, ...}
│   └── ...
├── media/            # 下载的图片等媒体文件
├── md/               # Markdown 导出（可选）
├── index.json        # 全局词条索引
└── state.db          # SQLite 增量更新状态
```

## 定期更新

推荐通过 cron / 计划任务每周运行一次增量更新：

```bash
0 3 * * 0 cd /path/to/santi-scraper && python scraper.py --incremental
```

## 技术栈

- Python 3.8+（纯标准库）
- MediaWiki API（`santi.huijiwiki.com/api.php`）
- SQLite 增量状态管理
