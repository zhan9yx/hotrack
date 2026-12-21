#!/usr/bin/env bash
set -euo pipefail

# Unified Delta daily sync wrapper for 好货风向标 (zero frontend rebuild)
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

exec python3 "$ROOT_DIR/scripts/daily_sync.py" "$@"
