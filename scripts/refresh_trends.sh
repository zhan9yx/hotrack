#!/usr/bin/env bash
set -euo pipefail

# One-click & scheduled local refresh pipeline for 好货风向标
# Usage:
#   ./scripts/refresh_trends.sh              # Collect live signals + Helium XHigh enrich + build + git push
#   ./scripts/refresh_trends.sh --no-push    # Refresh & build locally without pushing
#   ./scripts/refresh_trends.sh --signals-only  # Only refresh channel signals (skip Helium LLM call)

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

echo "[$(date '+%Y-%m-%d %H:%M:%S')] 1/4 采集国内 6 大公开渠道实时热点..."
python3 scripts/collect_signals.py

echo "[$(date '+%Y-%m-%d %H:%M:%S')] 2/4 调用本机 Helium (XHigh) 整理爸妈选品早晚报..."
if [ "$SIGNALS_ONLY" = true ]; then
  python3 scripts/helium_enrich.py --signals-only
else
  if ! python3 scripts/helium_enrich.py --model gemini-helium-xhigh; then
    echo "[warn] Helium 本次调用异常，自动降级为仅同步渠道热词快照，确保网站不中断..."
    python3 scripts/helium_enrich.py --signals-only
  fi
fi

echo "[$(date '+%Y-%m-%d %H:%M:%S')] 3/4 校验前端构建..."
npm run build

if [ "$DO_PUSH" = true ] && git remote get-url origin >/dev/null 2>&1; then
  echo "[$(date '+%Y-%m-%d %H:%M:%S')] 4/4 同步推送到 GitHub 自动触发上线..."
  git add public/data/trends.json docs
  if ! git diff --cached --quiet; then
    git commit -m "chore(trends): 每日 19:00 Helium 自动刷新国内选品热点 ($(date '+%Y-%m-%d %H:%M'))"
    git push origin main
    echo "[done] 已推送至 GitHub，约 30 秒后网页自动更新。"
  else
    echo "[done] 数据无变化，跳过提交。"
  fi
else
  echo "[done] 本机刷新并构建完成（未推送远程）。"
fi
