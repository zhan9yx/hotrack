---
name: hotrack-daily-sync
description: 好货风向标低 Token 增量 Delta 每日同步流程。运行 scripts/refresh_trends.sh 一键完成海内外信号采集、<=1.5KB 压缩、Helium Delta 增量更新、自动归档、0-Token 真实参考图抓取与免重建 docs/ 镜像发布。
---

# hotrack-daily-sync

用于每日北京时间 19:00 定时任务或手动一键刷新「好货风向标」数据。

## 单步执行

直接运行统一入口脚本（不要在对话中反复读取 `trends.json` 或 `raw_signals.json`）：

```bash
/bin/bash /Users/yixuan.zhang/Documents/gadgets/hotrack/scripts/refresh_trends.sh
```

常用调试参数：
- 仅本地同步、不提交不推送：`--no-push`
- 仅刷新汇率与时间戳（0 LLM Token）：`--signals-only`

## 内部自动完成的 5 个步骤

1. `scripts/collect_signals.py`：采集国内 6 大渠道与海外社区热词 + 实时汇率，输出 `raw_signals.json` 与 `<= 1.5 KB` 的去噪压缩摘要 `signals_compact.txt`。
2. `scripts/helium_enrich.py`：以 **Delta 增量模式**调用 `agy --model gemini-helium-xhigh --print`（仅喂 `<1.5 KB` 摘要 + 24 行极简商品清单，仅输出 3–6 款替换商品 + 1 篇微课 + 热度/风向），并遵循 `.agents/skills/hotrack-copywriting/SKILL.md` 为每款新增/替换商品同步生成去 AI 味、合规、含诚实边界提醒的 `copyDrafts`（小红书开箱/痛点/边界 + 台湾繁体 + 东南亚简短英文与中文释义）；由 Python 确定性清洗合并为 24 款（每类 8 款）、保留最近 5 篇微课、并更新 `public/data/archive/YYYY-MM-DD.json` 与 `index.json`（保留 30 天）。
3. `scripts/fetch_real_photos.py`：仅对新增或更名商品优先从 1688 货源聚合页（fallback 360/Bing CN 图片）抓取真实商品参考图并记录 `imageSourceUrl`（0 Token，跳过已有图片，无 AI 生图）。
4. 免重建镜像同步：`public/data/`（排除 `trends.prev.json`）与 `public/images/products/` 直接同步至 `docs/`，不运行 `npm run build`。
5. 若存在变更且未传 `--no-push`，仅暂存数据、存档与商品图目录并推送 `origin main`。

## 汇报规范

脚本结束后，仅依据终端输出简短汇报：采集渠道数、估算输入/输出 Token、更新商品/图片数、归档天数与是否已推送。
