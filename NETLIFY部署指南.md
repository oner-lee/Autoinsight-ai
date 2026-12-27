# 手机天天自动刷新闻 · 部署指南（已上线 ✅）

## 你的网站（现在就能用）

**主网址（GitHub Pages，完全免费、无限制）：**

> ### https://oner-lee.github.io/Autoinsight-ai/

- 手机浏览器打开 → iPhone Safari：分享 → 添加到主屏幕；Android Chrome：菜单 → 安装应用
- 每天 **07:30（上海时间）** 云端自动采集新闻 → 分析 → 生成简报 → 自动发布，**电脑不需要开机**
- 已实测上线：81条真实新闻、3期简报、149家客户，浏览器验收 8/8 PASS、0报错0缺失

备用网址（Netlify，同一份数据）：https://autoinsight-ai-j5c8.netlify.app
（需在 Netlify 后台关闭站点保护后手机才能访问，见下文）

## 架构（全自动，零费用）

```
GitHub Actions（免费云端定时任务，每天07:30上海时间）
   └─ 真实采集18个新闻源 → 规则引擎分析 → 生成每日简报
   └─ 历史数据库备份在 gh-pages/_db/（新闻持续累积、去重，永不丢失）
   └─ 导出全部数据为 JSON 快照 → 自动发布到 gh-pages 分支
        └─ GitHub Pages 自动上线（免费、无部署次数限制）
        └─ 同时提交回 main → Netlify 自动重新部署（备用网址）
```

- 采集/分析/简报全部在 GitHub 云端服务器执行，与你的电脑完全无关
- 前端为"静态展示版"：浏览/搜索/筛选/简报全部可用；收藏/导入/编辑等写操作自动隐藏（需完整版后端）

## 费用说明（重要）

| 服务 | 费用 | 限制 |
|---|---|---|
| **GitHub Pages + Actions（主方案）** | **完全免费** | 公开仓库无限制；Actions 每月2000分钟（本项目每天约4分钟，绰绰有余） |
| Netlify（备用） | 免费版每月300积分 | 每次部署15积分 → **每天自动部署约20天后积分耗尽，网站暂停到下月**。所以以 GitHub Pages 为主 |
| AI增强分析（可选） | 取决于你的LLM API | 不配置则用内置规则引擎（免费，已够用） |

> 注意：GitHub Pages 免费版要求仓库 Public（已按你的确认设为公开）。仓库内无任何密钥（.env已排除），只有代码和公开新闻数据。

## 日常使用（无需任何操作）

- 每天 07:30 自动更新，手机点开即是最新
- **手动加急更新**：GitHub 仓库 → Actions → "Daily AutoInsight Collect & Publish" → Run workflow
- 查看运行状态：https://github.com/oner-lee/Autoinsight-ai/actions
- 若 Actions 60天无仓库活动会自动暂停（GitHub会发邮件提醒），点一下重新启用即可；每天的数据提交通常会保持活跃

## Netlify 备用网址启用步骤（可选）

1. 登录 https://app.netlify.com → 站点 autoinsight-ai-j5c8 → **Site configuration → Access & security → Visitor access → 关闭 Site protection**（否则手机打开要求登录Netlify）
2. Deploys 页面确认最新部署为 Published（main 分支已含 frontend/dist，netlify.toml 已配置发布目录）
3. 记住积分限制：作为备用即可，日常用 GitHub Pages 主网址

## 本次修复的BUG记录

1. **Netlify "Deploy directory frontend/dist does not exist"**：仓库 .gitignore 里的 `dist/` 规则把整个前端产物排除，推上去的仓库没有网站文件 → 已删除该规则并补传全部3463个文件
2. **云端采集崩溃**：导出脚本统计字段写错（new_articles → 实际模型字段 new_count）→ 已修复，云端全流程实测跑通
3. **历史丢失隐患**：Actions Cache 7天过期会导致新闻库清零 → 改为把数据库备份到 gh-pages/_db/，每日恢复+累积（已实测：81条历史完整保留）
4. **GitHub Pages 子路径适配**：vite base、快照URL、PWA manifest/SW 全部适配 /Autoinsight-ai/ 子路径

## 可选增强

- **AI增强分析**：仓库 Settings → Secrets and variables → Actions → 添加 `LLM_API_BASE` / `LLM_API_KEY` / `LLM_MODEL`（OpenAI兼容API），次日采集自动生效
- **完整交互版**（收藏/导入/机会管理）：需要24小时运行的后端，见 README「公网部署」（Render/云服务器）

## 已验证（真实线上实测）

- GitHub Pages 线上浏览器验收 **8/8 PASS**：首页15条新闻+统计/文章详情/发现页7天+75+筛选/搜索比亚迪12条/简报/149家客户/375px无横向溢出（scrollWidth=360）
- 控制台 **0 error、0 个404**，全部 data/*.json 请求200
- GitHub Actions 云端采集→分析→简报→发布 **全流程成功**（run #5、#6 全绿）
- 历史累积验证：数据库恢复后 81 条新闻、3 期简报完整保留