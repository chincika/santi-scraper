"""
三体Wiki全站镜像爬虫 - 配置文件
"""

# Wiki 站点配置
WIKI_BASE = "https://santi.huijiwiki.com"
API = f"{WIKI_BASE}/api.php"

# 存储路径
DATA_DIR = "data"
PAGES_DIR = f"{DATA_DIR}/pages"
MEDIA_DIR = f"{DATA_DIR}/media"
MD_DIR = f"{DATA_DIR}/md"
STATE_DB = f"{DATA_DIR}/state.db"

# 爬取配置
REQUEST_DELAY = 0.15       # 每次请求间隔（秒），礼貌爬取
BATCH_SIZE = 50           # 每批请求的页数（MediaWiki API 上限）
MAX_RETRIES = 3            # 请求失败重试次数
TIMEOUT = 30               # 请求超时（秒）

# 用户代理 (需模拟浏览器UA以避免403)
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
