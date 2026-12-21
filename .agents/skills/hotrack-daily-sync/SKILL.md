---
name: hotrack-daily-sync
description: 好货风向标低 Token 增量 Delta 每日同步流程。运行 scripts/refresh_trends.sh 一键完成高意图海内外信号与节令日历采集、<=1.8KB 压缩、0-Token 1688 供给抽样与五维100分评估、Helium Delta 增量更新、自动归档、0-Token 真实参考图抓取与免重建 docs/ 镜像发布。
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
- 仅刷新汇率与节令时间戳（0 LLM Token）：`--signals-only`
- 单独重算全站 24 款五维评分（0 LLM Token）：`python3 scripts/helium_enrich.py --rescore-only`（加 `--probe-all` 可预热 1688 供给缓存）

## 内部自动完成的 5 个步骤

1. `scripts/collect_signals.py`：运行 0-Token 节令备货日历，采集高购买意图国内源（淘宝痛点+应季下拉词、限频 1688 供给下拉词与 offer 数、百度 UTF-8 购物意图词）与海外源（Google TW/MY/PH Shopee 搜索建议、11 个垂直 Reddit 社区、新马台菲泰 Google Trends 生活过滤）及轻度热榜白名单 hints，输出 `raw_signals.json` 与 `<= 1.8 KB` 的去噪压缩摘要 `signals_compact.txt`。
2. `scripts/helium_enrich.py`：调用 `scripts/fetch_real_photos.py` 导出的 0-Token `probe_1688_supply()`（写入 `scripts/.supply_cache.json`，TTL 7 天），按五维 100 分制（需求真实度 25 + 1688 供给竞争 20 + 利润倍率价格带 25 + 履约轻小低退货 15 + 节令卡位视觉传播 15）与细分类目软上限（全站 <=3，单类 <=2）排出四级替换候选；以 **Delta 增量模式**调用 `agy --model gemini-helium-xhigh --print` 仅输出 3–6 款替换商品 + 1 篇微课 + 热度/风向，并为新品生成去 AI 味 `copyDrafts`（遵循 `.agents/skills/hotrack-copywriting/SKILL.md`），合并后写入 `selectionScore` / `hitAngle` / `selectionReasons` / `activeSeasonPeaks` / `selectionMethod` 并更新 `public/data/archive/YYYY-MM-DD.json` 与 `index.json`（保留 30 天）。
3. `scripts/fetch_real_photos.py`：仅对新增或更名商品优先从 1688 货源聚合页（fallback 360/Bing CN 图片）抓取真实商品参考图并记录 `imageSourceUrl`（0 Token，跳过已有图片，无 AI 生图）。
4. 免重建镜像同步：`public/data/`（排除 `trends.prev.json`）与 `public/images/products/` 直接同步至 `docs/`，不运行 `npm run build`。
5. 若存在变更且未传 `--no-push`，仅暂存数据、存档与商品图目录并推送 `origin main`。

## 汇报规范

脚本结束后，仅依据终端输出简短汇报：采集渠道数、活跃节令窗口、1688 探测命中数、评分分布、估算输入/输出 Token、更新商品/图片数、归档天数与是否已推送。
