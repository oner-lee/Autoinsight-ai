# Netlify 手机天天自动刷新闻 · 部署指南

目标：**手机随时打开 Netlify 网址就是最新新闻，每天 07:30 自动采集，电脑不需要开机。**

## 架构（为什么只传 dist 不够）

Netlify 只能托管静态页面，不能运行 Python 后端。解决方案：

```
GitHub Actions（免费云端定时任务，每天07:30上海时间）
   └─ 真实采集22个新闻源 → 规则引擎分析 → 生成每日简报
   └─ 导出全部数据为 JSON 快照（frontend/dist/data/*.json）
   └─ 自动 git push
        └─ Netlify 检测到提交 → 自动重新部署（约1分钟）
             └─ 手机打开网址 = 当天最新数据（HTTPS，可安装PWA）
```

- 采集/分析/简报全部在 GitHub 云端服务器执行，**与你的电脑完全无关**
- 数据库通过 Actions Cache 在每日运行间传递，新闻持续累积、去重
- 前端为"静态展示版"：浏览/搜索/筛选/简报全部可用；收藏/导入/编辑等写操作自动隐藏（需完整版后端）

## 部署步骤（一次性，约15分钟）

### 第1步：创建 GitHub 仓库并推送代码

1. 注册/登录 https://github.com → New repository → 名称如 `autoinsight-ai` → **Private 或 Public 均可**（Actions 都免费）
2. 在电脑 PowerShell 执行（把 URL 换成你的仓库）：

```powershell
cd c:\QoderLearning\1211\z000pyzt\autoinsight-ai
git init
git add .
git commit -m "AutoInsight AI: static edition with daily cloud collection"
git branch -M main
git remote add origin https://github.com/你的用户名/autoinsight-ai.git
git push -u origin main
```

> 注意：`frontend/dist`（含数据快照）必须提交，不要被 .gitignore 排除。

### 第2步：启用 GitHub Actions

1. 仓库页面 → **Actions** 标签 → 若提示启用 workflow 点确认
2. 左侧选 "Daily AutoInsight Collect & Export" → **Run workflow**（手动立即跑第一次）
3. 等待约5-10分钟变绿 ✓。此后每天 07:30（上海时间）自动运行
4. 运行完成后仓库会多一条 `data: daily collect ...` 提交（最新新闻数据）

> 若 Actions 60天无仓库活动会自动暂停（GitHub会发邮件提醒），点一下重新启用即可；每天的数据提交通常会保持活跃。

### 第3步：Netlify 关联仓库（不要再用拖拽上传）

1. 登录 https://app.netlify.com → **Add new site → Import an existing project**
2. 选 GitHub → 授权 → 选择 `autoinsight-ai` 仓库
3. 构建设置：**Build command 留空**，**Publish directory 填 `frontend/dist`**（仓库里的 netlify.toml 已自动配置，通常无需手填）
4. Deploy site → 约1分钟后获得 `https://xxx.netlify.app` 网址
5. 此后 GitHub 每天推数据 → Netlify **自动重新部署**，无需任何手动操作

### 第4步：手机安装

1. 手机浏览器打开 `https://xxx.netlify.app`
2. iPhone Safari：分享 → 添加到主屏幕；Android Chrome：菜单 → 安装应用
3. 删除旧的失效图标。以后每天点开就是最新新闻

## 立即体验（不等 GitHub）

项目根目录 **`autoinsight-netlify-static.zip`**（1.8MB）是已开启静态模式、含当前55条真实新闻的完整包：
Netlify → Sites → 拖拽 zip 到部署区即可先看起来。但**拖拽上传不会自动更新**，天天自动刷新闻必须走上面 Git 关联方式。

## 可选增强

- **AI增强分析**：仓库 Settings → Secrets and variables → Actions → 添加 `LLM_API_BASE` / `LLM_API_KEY` / `LLM_MODEL`（OpenAI兼容API），次日采集自动生效
- **手动加急更新**：Actions → Run workflow 随时触发一次采集+部署
- **完整交互版**（收藏/导入/机会管理）：需要24小时运行的后端，见 README「公网部署」（Render/云服务器）

## 已验证（本地实测）

- 静态版浏览器验收 7/7 PASS：首页/6个分类tab/重要性排序/发现页全部筛选组合/搜索比亚迪12条/简报/149家客户/机会页
- 控制台 0 error、0 个404；375px 无横向溢出
- 数据快照3450个JSON共2.7MB，全部来自真实采集+规则引擎，无伪造数据