#!/usr/bin/env bash
set -euo pipefail

# Daily & one-click refresh pipeline for 好货风向标
# 1. Collects 10 live domestic + overseas channels (incl. Reddit, X, SEA Google Trends) + live FX rates
# 2. Runs Gemini Helium (XHigh) to refresh curated picks, consumer radar highlights & daily micro-lessons
# 3. Ensures local product photography exists for every item
# 4. Rebuilds dist/ and docs/ and pushes to GitHub Pages (and EdgeOne/Cloudflare if linked)

export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

DO_PUSH=true
SIGNALS_ONLY=false

for arg in "$@"; do
  case "$arg" in
    --no-push) DO_PUSH=false ;;
    --signals-only) SIGNALS_ONLY=true ;;
  esac
done

echo "[$(date '+%Y-%m-%d %H:%M:%S')] 1/5 采集国内 6 大渠道与海外社区（Reddit / X / 东南亚热搜）及实时汇率..."
python3 scripts/collect_signals.py

echo "[$(date '+%Y-%m-%d %H:%M:%S')] 2/5 调用本机 Helium (XHigh) 更新选品早晚报、消费风向与每日微课..."
if [ "$SIGNALS_ONLY" = true ]; then
  python3 scripts/helium_enrich.py --signals-only
else
  if ! python3 scripts/helium_enrich.py --model gemini-helium-xhigh; then
    echo "[warn] Helium 调用异常，降级为同步最新汇率与时间，保障网站稳定..."
    python3 scripts/helium_enrich.py --signals-only
  fi
fi

echo "[$(date '+%Y-%m-%d %H:%M:%S')] 3/5 检查并同步本地商品实拍图..."
python3 scripts/fetch_product_images.py

echo "[$(date '+%Y-%m-%d %H:%M:%S')] 4/5 校验前端构建与静态产物..."
npm run build

if [ "$DO_PUSH" = true ] && git remote get-url origin >/dev/null 2>&1; then
  echo "[$(date '+%Y-%m-%d %H:%M:%S')] 5/5 推送更新到 GitHub 自动上线..."
  git add public/data/trends.json public/images/products docs
  if ! git diff --cached --quiet; then
    git commit -m "chore(trends): 每日 19:00 Helium 自动刷新海内外选品与微课 ($(date '+%Y-%m-%d %H:%M'))"
    git push origin main
    echo "[done] 已推送至 GitHub，约 30 秒后网页自动更新。"
  else
    echo "[done] 数据无变化，跳过提交。"
  fi
else
  echo "[done] 本机刷新并构建完成（未推送远程）。"
fi
