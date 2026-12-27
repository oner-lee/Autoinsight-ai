# AutoInsight AI — 汽车产业智能情报雷达

Automotive Industry Intelligence & Opportunity Radar

面向汽车动力总成与工业自动化专家的 **Mobile First PWA** 情报系统：自动采集真实汽车行业新闻 → 规则引擎分析制造投资信号 → 映射西门子DI业务机会 → 客户监控与机会追踪 → 每日情报简报。

**Offline-AI / API-Free First 架构**：不配置任何大模型API，全部核心功能照常运行。AI仅作为可选增强。

---

## 一、快速开始

### 环境要求
- Python 3.10+（实测 3.12）
- Node.js 18+（实测 26，仅前端构建需要）

### 1. 安装后端依赖
```powershell
cd autoinsight-ai\backend
python -m pip install -r requirements.txt
```

### 2. 配置（可选）
```powershell
copy .env.example .env
```
- 默认零配置即可运行（SQLite + 规则引擎）。
- 需要AI增强时填写 `LLM_API_BASE / LLM_API_KEY / LLM_MODEL`（OpenAI兼容API）。
- 需要深度研究联网检索时填写 `SEARCH_API_BASE / SEARCH_API_KEY`（如Brave Search）。
- **密钥只存在后端 `.env`，前端永不接触。**

### 3. 构建前端（PWA生产包）
```powershell
cd ..\frontend
npm install
npm run build
```

### 4. 启动
```powershell
cd ..\backend
$env:PORT="8301"
python -m uvicorn app.main:app --host 0.0.0.0 --port 8301
```
或直接双击根目录 **`启动AutoInsight.bat`**。

**电脑端一键体验**：双击 **`电脑端体验AutoInsight.bat`** —— 自动检测/启动后端、等待就绪并打开浏览器（后端已运行时直接打开页面）。

**一键测试**：双击 **`一键测试AutoInsight.bat`** —— 依次运行规则引擎单测（22项）+ 端到端API测试（41项，含真实采集，约1-3分钟），末尾显示通过/失败汇总。

首次启动自动完成：建库（17张表）→ 预置7个真实RSS源 + 11个公众号观察清单 + 149家行业头部观察客户（按八大行业分组）→ 启动每日07:30（上海时间）定时采集。

### 5. 访问
| 场景 | 地址 |
|---|---|
| 电脑浏览器 | http://localhost:8301 |
| 手机（同一Wi-Fi） | http://<电脑IP>:8301 |
| 开发模式（热更新） | 双击 `启动AutoInsight(开发模式).bat` → http://localhost:5300 |

**手机安装到主屏幕**：
- iPhone Safari：分享按钮 → 「添加到主屏幕」
- Android Chrome：菜单 → 「安装应用」

安装后支持离线阅读已缓存新闻（Service Worker NetworkFirst 缓存API + 预缓存应用壳）。

---

## 二、数据库

- 本地：SQLite（`backend/data/autoinsight.db`，WAL模式），启动自动建库，无需手工初始化。
- 迁移：Alembic（`backend/alembic/`，初始版本 `0001_initial` 含17张表）。
  ```powershell
  cd backend
  python -m alembic upgrade head     # 全新建库
  python -m alembic current          # 查看当前版本
  python -m alembic revision --autogenerate -m "描述"   # 模型变更后生成新迁移
  ```
- 生产 PostgreSQL：安装 `psycopg2-binary`，设置 `DATABASE_URL=postgresql+psycopg2://user:pass@host:5432/autoinsight`，执行 `alembic upgrade head`。
- 时间统一UTC存储，界面显示上海时间。URL规范化唯一约束 + 标题相似度去重。

## 三、新闻来源

**预置7个实测可访问的真实RSS源**：CnEVPost、CarNewsChina、Electrive、InsideEVs、新华网汽车、IT之家、Automotive World（该源近期返回403，失败会如实记录日志，可禁用）。

**11个微信公众号观察清单**（AI汽车制造业、未来机工所、驱动视界、EDC电驱未来、电动车千人会、智享新动力、NE时代新能源、智能制造之家、机床那座城、旺财电机与电控、压铸WEEKLY）：
- 官方账号ID/接口未验证，全部标记「需要用户提供文章链接」，**绝不伪造采集**。
- 使用方式：手机看到公众号文章 → 分享/复制链接 → App「导入新闻」粘贴URL → 自动提取标题/时间/正文（公开可访问部分）→ 规则分析入库。正文不可得时标记 `CONTENT_UNAVAILABLE`，只保留真实标题与链接。

**采集机制**：每日07:30自动 + 手动立即更新 + 按来源单独更新；窗口24h/3天/7天/30天；真实发布时间（RSS pubDate → URL日期 → 页面meta三级解析，无法确认标 `UNKNOWN_DATE`）；采集日志记录来源/耗时/成功/失败/原因；重复执行幂等不产生重复新闻。

## 四、智能分析（无AI依赖）

- **RuleBasedIntelligenceEngine**：5个知识库JSON（`backend/app/knowledge/`：automotive_keywords / manufacturing_processes / customer_aliases / investment_signals / siemens_di_mapping）。
- 9大分类：电驱 / 传统动力总成 / 商用车 / 线控底盘 / 轴向磁通电机 / 制造工艺 / 工业AI数字化 / 智能物流 / 工厂投资。
- **可解释评分0-100**：制造投资30 + 客户相关20 + DI相关20 + 紧迫性15 + 来源可靠15，每个子项给出命中理由。90+高度关注 / 75-89重点跟踪 / 60-74行业观察 / <60一般资讯。
- 特别规则：轴向磁通无量产证据封顶59分；玉柴等已有Transline标准的机加工客户优先SINUMERIK/Transline，不推荐SICAR替代。
- **抽取式摘要**：关键句提取自原文，不编造；无正文时只显示真实标题/描述。
- **IntelligenceProvider**：默认RuleBasedProvider；配置LLM后自动增强，AI失败自动回退规则引擎，采集阅读不中断。
- 事实分级：CONFIRMED_FACT / REASONABLE_INFERENCE / UNVERIFIED_HYPOTHESIS / RECOMMENDATION，推断绝不写成事实。

## 五、功能地图（底部导航）

- **首页**：统计卡片（今日新增/重点新闻/潜在机会/客户动态）、分类导航、新闻卡片（评分/客户标签/机会标签）、查看原文/深度研究/收藏。
- **发现**：关键词搜索（客户别名打通，搜"比亚迪"命中BYD英文报道）、分类/评分/时间过滤、同事件多媒体聚合。
- **机会**：机会卡片6状态流转（INDUSTRY_SIGNAL→…→CLOSED）、证据链（媒体新闻/AI推断/用户确认分色）、CSV/Markdown导出。AI推断升级为CONFIRMED_PROJECT必须用户手动操作并自动记录USER_CONFIRMED证据。
- **收藏**：收藏新闻列表，离线可读。
- **我的**：深色模式、安装指引、客户观察清单（**149家头部企业**，按行业分组：整车/商用车47、电驱24、传统动力总成21、线控底盘17、轴向磁通电机7、制造工艺/装备17、工业AI/自动化7、智能物流9；支持行业筛选与企业名/别名搜索；档案含别名/产品/工艺/现有标准）、来源管理（RSS状态/公众号清单/采集日志）、深度研究（7步任务+11节报告，无搜索服务时明确「研究受限」）、每日简报（六节内容，复制/导出MD）、导入新闻（URL粘贴/手动正文/Web Share Target）、AI服务状态（Key掩码显示）。

## 六、部署

**局域网/单机**（推荐起步）：`启动AutoInsight.bat`，手机同Wi-Fi访问。定时采集由服务器端APScheduler执行，不依赖手机打开浏览器。多实例部署时调度器通过端口锁保证只有一个实例执行定时任务。

**公网部署**（手机随时访问需HTTPS才能完整使用PWA安装/Share Target）：
1. 云服务器/内网穿透 + 反向代理（Nginx/Caddy）终止HTTPS，转发到8301。
2. `uvicorn app.main:app --host 0.0.0.0 --port 8301`（可用 NSSM/系统服务守护）。
3. PostgreSQL替换SQLite（见上文）。
4. 生产多进程时将 `SCHEDULER_ENABLED=0` 交给独立调度进程（`python -c "from app.main import ..."` 或系统cron调用 `POST /api/collect` 与 `POST /api/briefings/generate`）。

**Netlify 静态托管（重要：只传 dist 不够！）**

Netlify 只能托管静态页面，**不能运行 Python 后端**。只上传 `frontend/dist` 会得到一个没有任何数据的空壳（所有 `/api/*` 请求 404）。本项目提供两种解法：

**方案一：静态展示版 + GitHub Actions 每日云端采集（免费，手机天天自动刷新闻，推荐）**

完整步骤见 **[NETLIFY部署指南.md](NETLIFY部署指南.md)**。原理：
- `.github/workflows/daily-collect.yml` 每天 07:30（上海时间）在 GitHub 云端服务器真实采集→规则分析→生成简报→导出全量 JSON 快照（`frontend/dist/data/`，由 `backend/scripts/export_static.py` 生成，与前端 `snapFile()` 同一命名算法）→自动 push
- Netlify 关联 Git 仓库后自动重新部署，手机打开即最新数据，电脑无需开机
- 前端 `config.js` 设 `window.AUTOINSIGHT_STATIC = true` 进入静态只读模式：浏览/搜索/筛选/简报全可用，写操作入口自动隐藏
- `npm run build` 已集成快照导出（vite 清空 dist 后自动重新生成）
- 数据库经 Actions Cache 跨日传递，新闻持续累积去重

**方案二：静态页 + 公网完整版后端（全交互）**

1. 后端跑在公网 HTTPS 地址（云服务器，或本机 + Cloudflare Tunnel/ngrok 穿透）。
2. 部署包 `config.js` 设置：`window.AUTOINSIGHT_API_BASE = 'https://你的后端HTTPS地址';`
3. 后端 CORS 已全开放；API Key 仍只存后端。本机+穿透方案要求电脑开机且后端运行。

**云端完整版（Docker）**：项目根 `Dockerfile` + `render.yaml` 可直接部署 Render（后端+前端一体，永久在线+持久磁盘，`COLLECT_ON_STARTUP=1` 首次部署立即补采）。

## 七、测试

```powershell
cd backend
python tests\rule_engine_test.py    # 规则引擎单测（22项，无需后端运行）
python tests\e2e_test.py            # 端到端41项（需后端运行在8301）
```
测试报告见 [TEST_REPORT.md](TEST_REPORT.md)。验收截图 `acc_375_*.png` / `acc_320_home.png`。

## 八、项目结构

```
autoinsight-ai/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI 47路由 + APScheduler + SPA托管
│   │   ├── config.py            # 环境变量配置（.env）
│   │   ├── models.py            # SQLAlchemy 17张表
│   │   ├── seed.py              # 预置来源/公众号/客户
│   │   ├── knowledge/           # 5个行业知识库JSON
│   │   ├── intelligence/        # 规则引擎/抽取式摘要/Provider(LLM可选)
│   │   ├── collectors/          # RSS采集/正文提取/去重/事件聚合
│   │   └── services/            # 每日简报/深度研究
│   ├── alembic/                 # 数据库迁移
│   ├── tests/                   # 单测+端到端测试
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/                     # React18+TS+Tailwind，13页面
│   ├── vite.config.ts           # PWA(manifest/SW/share_target)+代理
│   └── dist/                    # 构建产物（后端直接托管）
├── 启动AutoInsight.bat
├── 启动AutoInsight(开发模式).bat
├── 电脑端体验AutoInsight.bat        # 一键启动并打开浏览器
├── 一键测试AutoInsight.bat          # 单测22项 + E2E 41项
├── README.md / TEST_REPORT.md
└── acc_*.png                    # 验收截图
```

## 九、已知限制

见 TEST_REPORT.md「尚未实现功能清单」。要点：公众号无自动采集（合法途径限制，需手动链接）；深度研究联网检索需配置搜索API；视频号仅支持链接收藏+手动字幕文本导入；PDF导出与推送通知为后续阶段。