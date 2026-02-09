# 二手车价格追踪（V1）设计

更新时间：2026-02-09

## 1. 目标与范围

### V1 目标
- 聚合多个二手车平台的车源列表（先从 1~2 个平台适配开始）
- 持续抓取并记录“价格历史”（可视化/列表）
- 支持“搜索订阅”（按条件定时扫全网）
- 为后续“消息通知（降价/新上架/低于阈值）”预留事件与规则模型

### V1 不做（先留口子）
- 登录/多用户体系（默认单用户或先不做账户）
- 复杂反爬对抗（先做温和抓取、限速、可配置 UA/代理）
- 全量车型标准化（先存原始字段 + 部分关键字段标准化）

## 2. 核心概念（对象）

- **Platform**：平台（懂车帝/瓜子/闲鱼等）
- **Listing**：车源条目（平台上的一个发布帖/商品）
- **Snapshot**：一次抓取时刻对该 Listing 的“状态快照”（价格、里程、标题、地区等）
- **PriceEvent**：从快照推导出的“价格变动事件”（用于历史展示与通知触发）
- **SearchSubscription**：一组搜索条件（平台+筛选条件），系统定时执行
- **SearchRun**：某次订阅的执行记录（抓取范围、耗时、结果数量）
- **Discovery**：车源是“从哪里发现的”（哪次订阅/哪次运行/哪个列表页）

> 关键点：**快照用于可追溯与纠错；事件用于展示与通知。**

## 3. 历史价格“记录形式”推荐

你提到“什么形式的记录会好点”，这里给 3 种常见形式与建议组合。

### 3.1 方案 A：全量快照（Snapshot timeline）
- 每次抓取都存一条快照（或字段变化才存）
- 优点：可追溯，后续想补算指标/事件更自由
- 缺点：数据量更大；展示时需要聚合/抽样

### 3.2 方案 B：仅存“变更事件”（Event sourcing for price)
- 只有价格变化时才写入一条 price_change
- 优点：数据量小，历史展示直接用
- 缺点：缺少当时其他字段（里程/标题）变化的上下文；误解析难回溯

### 3.3 方案 C：聚合时间序列（日/小时粒度）
- 按天存 min/avg/max 或最新价
- 优点：适合搜索维度的趋势图、分布
- 缺点：不适合单车源级别的精确追踪

### 推荐：A + B（必要时加 C）
- **入库层存快照（A）**：但做“去重/变更才落库”控制规模
- **派生层生成价格事件（B）**：用于 UI 列表与通知触发
- **搜索趋势可后算（C）**：等你要做全站看板再加

## 4. 数据模型（PostgreSQL 推荐）

> 下面给出偏实用的表设计（字段可按平台逐步补齐）。

### 4.1 platform
- id (pk)
- code (unique) 例如 `dcd` / `guazi`
- name
- base_url

### 4.2 listing（车源主表）
- id (pk)
- platform_id (fk)
- external_id (平台侧 id，platform_id + external_id 唯一)
- url（原帖深链，点开可跳转到具体帖子）
- title
- seller_type（个人/车商/未知，可空）
- seller_name（发布者昵称/车商店名，可空）
- seller_id（平台侧发布者 id，可空）
- location_text（城市/区县，原始）
- status（active/inactive/removed）
- first_seen_at
- last_seen_at
- last_crawled_at
- published_at（平台显示的发布时间，可空）
- vehicle_fingerprint（可空，用于跨帖归并：VIN/车架号最优；其次车牌/发动机号；再不行用“品牌+车系+年款+里程+城市+首图hash”近似）

索引建议：
- unique(platform_id, external_id)
- index(last_seen_at)
- index(vehicle_fingerprint)

说明：
- `url` 是“具体哪一个帖子”的链接（不是搜索页链接），用于 UI 一键跳转。
- 另外可选增加 `raw_json`（jsonb）保存原始字段，方便后续补解析或排查。

### 4.3 listing_snapshot（快照表）
- id (pk)
- listing_id (fk)
- captured_at（抓取时间）
- price_cny（整数，单位元；价格面议/未知则置空）
- mileage_km（整数，可空）
- attributes_json（jsonb：年款、排量、变速箱、上牌时间、过户次数…原始+结构化混合）
- content_hash（对核心字段做 hash：price/mileage/title/location/关键属性；用于去重）

写入策略：
- 若 content_hash 与上一条快照相同，则不写入（减少噪声）
- 或设置“最小间隔”比如同价同里程 24h 内不重复写

索引建议：
- index(listing_id, captured_at desc)
- index(captured_at)

### 4.4 listing_price_event（价格事件表，派生）
- id (pk)
- listing_id (fk)
- event_at（= 新快照 captured_at）
- old_price_cny
- new_price_cny
- delta_cny（new-old）
- snapshot_id（指向触发事件的快照）

生成逻辑：
- 对每个 listing 的快照按时间排序
- 若 price 从 A -> B 且 A/B 都非空 且 A != B，则生成事件

### 4.5 search_subscription（搜索订阅）
- id (pk)
- name
- platform_id（先允许单平台订阅；要多平台可做中间表）
- query_json（jsonb：品牌、车系、价格区间、里程、城市、关键词、排序等）
- schedule_cron（例如 `*/30 * * * *`）
- enabled
- created_at

### 4.6 search_run（订阅执行记录）
- id (pk)
- search_subscription_id (fk)
- run_at
- status（success/failed/partial）
- fetched_count
- new_listing_count
- updated_listing_count
- notes（错误摘要）

### 4.7 search_run_result（可选）
用于追溯某次 run 对应的命中列表：
- search_run_id
- listing_id
- rank（当次排序位置）

> 如果你不太关心 run 的回放，这张表可先不做。

### 4.8 listing_discovery（可选，但很实用：记录“数据源从哪来”）

用途：你提到“记录数据源、哪个发布的、网址，方便点进去”，其中“网址/发布者”在 `listing` 中解决；
而“从哪次订阅/哪次运行发现”用这张表可以追溯。

- id (pk)
- listing_id (fk)
- search_subscription_id (fk，可空：也可能是手工添加或单次抓取)
- search_run_id (fk，可空)
- discovered_at
- source_url（发现时的列表页/搜索页 url，可空）
- source_rank（在列表页的排名，可空）

建议：V1 可以先不建表；当你开始做“订阅命中回放/为什么推荐了这条车源”时再加。

## 5. 抓取与入库流程（适配器模式）

### 5.1 组件划分
- **Scheduler**：按订阅触发抓取（cron/apscheduler/队列都行）
- **Platform Adapter**：每个平台一个抓取适配器
  - build_search_urls(query_json) -> urls
  - fetch(url) -> html/json
  - parse_listing_cards(html) -> candidate list
  - fetch_listing_detail(url) -> detail
  - normalize(raw) -> normalized fields
- **Ingestion**：
  - upsert listing
  - decide snapshot insert (dedupe)
  - generate price_event

### 5.2 去重与“下架”判定
- `listing` 用 (platform, external_id) 做强唯一
- 若连续 N 次订阅 run 中都未出现该 listing，可标 `inactive`
- 价格字段若解析失败，存 null，但不要生成 price_event

### 5.3 合规与稳定性
- 严格限速（每平台 QPS/并发可配置）
- Respect robots/站点条款（能用公开 API/RSS 优先）
- 失败重试 + 熔断（避免反复打爆同站）

## 6. 展示与交互（V1 页面建议）

### 6.1 首页 / 订阅列表
- 显示订阅名称、平台、条件摘要
- 显示“最近一次运行时间/结果数量/失败提示”

### 6.2 订阅详情页
- 当前命中列表（最新快照排序：最新发布/最低价/最新更新）
- 筛选：仅看降价、仅看新上架、价格区间

### 6.3 Listing 详情页（历史记录重点）
- 基本信息（标题、地区、关键属性）
- 数据源信息（平台、发布者/店铺名、发布时间）
- **打开原帖**：一个明显按钮/链接，直接跳转 `listing.url`
- **价格历史图**：折线图（按 price_event 或按 snapshot 抽样）
- **价格变动列表**：
  - 2026-02-09  8.8万 -> 8.5万（-3000）
- 快照时间线（可折叠，供排查）

> UI 上更“好看/好用”的通常是：**事件列表 + 折线图**，快照隐藏在“更多”。

## 7. 通知扩展（V2 预留）

### 7.1 通知规则
- price_drop_abs >= X
- price_drop_pct >= Y
- price <= threshold
- new_listing (首次出现)
- relisted (inactive 后再次出现)

表建议：notification_rule
- id
- scope（search_subscription 或 listing）
- rule_type
- rule_params_json
- channel（email/wechat/telegram/webhook…）
- enabled

### 7.2 事件总线/Outbox
- 当生成 `listing_price_event` 或 new_listing 时写入 `outbox_event`
- 通知 worker 轮询 outbox，投递到各 channel

这能保证：抓取入库与通知发送解耦，后续换 MQ（RabbitMQ/Redis Stream）也顺滑。

## 8. 技术栈建议（两条落地路径）

### 路径 1：Python（推荐起步）
- FastAPI（API + 简单后台）
- PostgreSQL（主存储）
- Playwright（必要时处理动态页面）+ httpx/requests（静态页）
- APScheduler / 系统 cron（定时任务）

### 路径 2：Node.js
- NestJS/Express
- Playwright/Puppeteer
- PostgreSQL

V1 关键不在框架，而在：**适配器结构 + 快照/事件模型**。

## 9. 里程碑（建议）
1) 选定 1 个平台，跑通：搜索抓取 -> listing/snapshot/event 入库
2) 做 Listing 详情页历史展示（事件列表+折线图）
3) 加搜索订阅与定时运行、run 记录
4) 再加第 2 个平台适配器
5) V2：规则通知 + outbox worker
