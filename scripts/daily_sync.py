#!/usr/bin/env python3
"""
Unified zero-rebuild daily sync entrypoint for 好货风向标.

Steps:
  1. Collect live high-buying-intent domestic + overseas signals & 0-token seasonal calendar
     -> raw_signals.json + <=1.8 KB signals_compact.txt.
  2. Run Helium Delta enrichment with 0-token 1688 supply probe cache, 100-point scoring,
     and 4-level category-rotation replacement (only 3-6 replacements + 1 micro-lesson + radar).
     Falls back to `--signals-only` if Helium fails so FX/archive stay fresh.
  3. Fetch zero-token real 1688 product reference photos (fallback 360/Bing CN) for new/renamed products.
  4. Re-snapshot today's archive (`public/data/archive/YYYY-MM-DD.json` + `index.json`).
  5. Mirror `public/data/` & `public/images/products/` directly to `docs/` (NO `npm run build`!).
  6. Optionally commit & push data/images/docs to GitHub Pages (skip with `--no-push`).
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = ROOT / "scripts"
TRENDS_PATH = ROOT / "public" / "data" / "trends.json"
IMG_DIR = ROOT / "public" / "images" / "products"
SIDECAR_PATH = IMG_DIR / ".image_sources.json"
CN_TZ = timezone(timedelta(hours=8))

sys.path.insert(0, str(SCRIPTS_DIR))
from helium_enrich import sync_public_to_docs, update_archive


def log(msg: str) -> None:
    ts = datetime.now(CN_TZ).strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{ts}] {msg}", flush=True)


def run_step(cmd: list[str], check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=ROOT, check=check)


def verify_photo_integrity(
    trends_path: Path = TRENDS_PATH,
    img_dir: Path = IMG_DIR,
    sidecar_path: Path = SIDECAR_PATH,
) -> list[str]:
    """Verify every product in trends.json has an existing .jpg and matching sidecar verifiedName."""
    errors: list[str] = []
    if not trends_path.exists():
        return [f"missing trends file: {trends_path}"]
    payload = json.loads(trends_path.read_text(encoding="utf-8"))
    sidecar: dict[str, dict] = (
        json.loads(sidecar_path.read_text(encoding="utf-8"))
        if sidecar_path.exists()
        else {}
    )
    for prod in payload.get("products", []):
        pid = str(prod.get("id") or "")
        pname = str(prod.get("name") or "")
        if not pid or not pname:
            errors.append(f"product missing id/name: {prod}")
            continue
        img_path = img_dir / f"{pid}.jpg"
        entry = sidecar.get(pid) or {}
        if not img_path.exists() or img_path.stat().st_size < 6000:
            errors.append(f"{pid}: missing or tiny image ({img_path.name})")
        if entry.get("verifiedName") != pname:
            errors.append(
                f"{pid}: sidecar verifiedName mismatch (got {entry.get('verifiedName')!r}, expected {pname!r})"
            )
        if entry.get("imageConfidence") == "flagged":
            errors.append(f"{pid}: photo flagged as low-confidence/unmatched ({pname})")
    return errors


def main() -> None:
    parser = argparse.ArgumentParser(description="好货风向标 增量每日同步管道（免前端重建）")
    parser.add_argument("--no-push", action="store_true", help="跳过 git commit / push")
    parser.add_argument("--signals-only", action="store_true", help="仅采集信号与汇率，不调用 Helium")
    parser.add_argument("--model", default="gemini-helium-xhigh", help="Helium 模型名称")
    args = parser.parse_args()

    log("1/5 采集高购买意图海内外信号与节令日历，生成 <=1.8KB 压缩摘要...")
    run_step([sys.executable, str(SCRIPTS_DIR / "collect_signals.py")])

    log("2/5 执行增量 Delta 更新与 0-Token 1688 供给抽样/五维100分评估...")
    if args.signals_only:
        run_step([sys.executable, str(SCRIPTS_DIR / "helium_enrich.py"), "--signals-only"])
    else:
        res = run_step(
            [sys.executable, str(SCRIPTS_DIR / "helium_enrich.py"), "--model", args.model],
            check=False,
        )
        if res.returncode != 0:
            log("[warn] Helium Delta 调用异常，降级为 --signals-only 同步最新汇率与节令...")
            run_step([sys.executable, str(SCRIPTS_DIR / "helium_enrich.py"), "--signals-only"])

    log("3/5 为新增/更名商品抓取 0-Token 1688 真实参考图（仅 trends.json，跳过已有验证图片）...")
    before_mtime = TRENDS_PATH.stat().st_mtime if TRENDS_PATH.exists() else 0
    fetch_res = run_step(
        [sys.executable, str(SCRIPTS_DIR / "fetch_real_photos.py"), "--no-archive"],
        check=False,
    )
    if fetch_res.returncode != 0:
        log(f"[warn] fetch_real_photos.py 返回码={fetch_res.returncode}，存在待人工复核的标记图片。")
    after_mtime = TRENDS_PATH.stat().st_mtime if TRENDS_PATH.exists() else 0
    if after_mtime > before_mtime and TRENDS_PATH.exists():
        # Re-save today's archive snapshot so updated image / imageSourceUrl match exactly
        payload = json.loads(TRENDS_PATH.read_text(encoding="utf-8"))
        update_archive(payload)

    integrity_errors = verify_photo_integrity()
    if integrity_errors:
        log(f"[ALERT] 图片完整性校验未通过（{len(integrity_errors)} 项）：")
        for err in integrity_errors:
            log(f"  - {err}")
        raise SystemExit(1)
    log("[ok] 图片完整性校验通过：24 款商品图片均存在且 sidecar verifiedName 与商品名称一致。")

    log("4/5 免重建镜像同步 public/data 与 public/images/products 到 docs/...")
    sync_public_to_docs()

    if args.no_push:
        log("[done] 本机增量同步完成（未执行 git commit/push）。")
        return

    remote_check = subprocess.run(
        ["git", "remote", "get-url", "origin"],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    if remote_check.returncode != 0:
        log("[done] 未配置 Git 远端 origin，本机增量同步完成。")
        return

    log("5/5 提交数据与存档变更并推送 GitHub 自动上线...")
    run_step([
        "git", "add",
        "public/data/trends.json",
        "public/data/archive",
        "public/images/products",
        "docs/data",
        "docs/images/products",
    ])
    diff_res = subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=ROOT)
    if diff_res.returncode == 0:
        log("[done] 数据与往期存档无变化，跳过提交。")
        return

    ts_short = datetime.now(CN_TZ).strftime("%Y-%m-%d %H:%M")
    run_step(["git", "commit", "-m", f"chore(trends): 每日 19:00 Delta 增量刷新选品与存档 ({ts_short})"])
    run_step(["git", "push", "origin", "main"])
    log("[done] 已推送至 GitHub，约 30 秒后网页自动更新。")


if __name__ == "__main__":
    main()
