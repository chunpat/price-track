# priceTrack

二手车价格追踪（V1）：全网追踪二手车价格、记录历史价格、支持搜索订阅与后续消息通知扩展。

- 设计文档：见 [docs/v1-design.md](docs/v1-design.md)

## 快速开始（瓜子二手车 MVP）

### 1) 安装依赖

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2) 运行抓取（默认北京）

```bash
python scripts/crawl_guazi.py --start-url https://www.guazi.com/bj/ --max-pages 2
```

抓取后会在 data/priceTrack.db 写入：
- listing（车源）
- listing_snapshot（快照）
- listing_price_event（价格变动）

### 3) 启动 API

```bash
python scripts/run_api.py
```

浏览：
- http://127.0.0.1:8000/health
- http://127.0.0.1:8000/listings
- http://127.0.0.1:8000/listings/{id}

## 说明

- 数据库连通性检查：
- ```bash
- python scripts/check_db_connection.py
- ```
- 该脚本会用 `.env`/`DATABASE_URL` 配置尝试连接 MySQL，并在失败时打印详细错误，方便调试凭据或权限。
- 
- 这是“第一个可行版本”，解析规则采用通用正则和兜底选择器，可能随页面变化而需要调整。
- 原帖跳转链接存储在 `listing.url`，可在详情接口中直接取用。
- 若需要更多字段（比如上牌时间、排量、变速箱），可在 [src/pricetrack/adapters/guazi.py](src/pricetrack/adapters/guazi.py) 中补解析并写入 `attributes_json`。
