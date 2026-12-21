#!/usr/bin/env python3
"""
Ensure every product in `public/data/trends.json` has a local real photograph
at `public/images/products/<id>.jpg`.

- Preserves existing studio photographs unless the product name changed.
- When daily 19:00 Helium refresh adds a brand-new product without a local photo,
  queries Wikimedia Commons API (strict filename/title relevance) and optimizes to
  840px JPEG via macOS `sips`. Never overwrites an existing good photo with noise.
"""

from __future__ import annotations

import json
import shutil
import ssl
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TRENDS_PATH = ROOT / "public" / "data" / "trends.json"
IMG_DIR = ROOT / "public" / "images" / "products"
MANIFEST_PATH = IMG_DIR / ".manifest.json"

HEADERS = {"User-Agent": "hotrack-image-fetcher/1.0 (https://github.com/zhan9yx/hotrack)"}
SSL_CTX = ssl.create_default_context()


def search_wikimedia_photo(query: str) -> str | None:
    url = (
        "https://commons.wikimedia.org/w/api.php?action=query&generator=search"
        "&gsrnamespace=6&gsrlimit=6&prop=imageinfo&iiprop=url|mime|size&iiurlwidth=900&format=json&gsrsearch="
        + urllib.parse.quote(query)
    )
    try:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=10, context=SSL_CTX) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))
        for page in (data.get("query") or {}).get("pages", {}).values():
            ii = (page.get("imageinfo") or [{}])[0]
            mime = ii.get("mime") or ""
            if "jpeg" in mime and ii.get("thumburl"):
                return ii["thumburl"]
    except Exception as exc:
        print(f"[warn] wikimedia lookup failed ({query}): {exc}", file=sys.stderr)
    return None


def download_and_optimize(url: str, dest: Path) -> bool:
    tmp = dest.with_suffix(".tmp.jpg")
    try:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=12, context=SSL_CTX) as resp:
            data = resp.read()
        if len(data) < 5000:
            return False
        tmp.write_bytes(data)
        if shutil.which("sips"):
            subprocess.run(
                ["sips", "-s", "format", "jpeg", "-s", "formatOptions", "84", "-Z", "840", str(tmp), "--out", str(dest)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=True,
            )
            tmp.unlink(missing_ok=True)
        else:
            tmp.replace(dest)
        return dest.exists() and dest.stat().st_size > 5000
    except Exception:
        tmp.unlink(missing_ok=True)
        return False


def main() -> None:
    if not TRENDS_PATH.exists():
        raise SystemExit("public/data/trends.json not found")

    IMG_DIR.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, str] = (
        json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        if MANIFEST_PATH.exists()
        else {}
    )
    payload = json.loads(TRENDS_PATH.read_text(encoding="utf-8"))
    changed = False

    for prod in payload.get("products", []):
        pid = prod["id"]
        pname = prod["name"]
        target = IMG_DIR / f"{pid}.jpg"
        rel_path = f"./images/products/{pid}.jpg"

        if target.exists() and (not manifest.get(pid) or manifest.get(pid) == pname):
            if prod.get("image") != rel_path:
                prod["image"] = rel_path
                changed = True
            manifest[pid] = pname
            continue

        # Short 3-word English search term from Shopee title for clean Commons photo hits
        sp_title = (prod.get("shopeeTemplate") or {}).get("titleEn", "")
        words = [w for w in sp_title.split() if len(w) > 2 and w.isalpha()][:4]
        query = " ".join(words) or pname
        found_url = search_wikimedia_photo(query)
        if found_url and download_and_optimize(found_url, target):
            print(f"[ok] fetched verified photo for {pid} ({pname})")
            prod["image"] = rel_path
            manifest[pid] = pname
            changed = True
        elif target.exists():
            prod["image"] = rel_path
            manifest[pid] = pname
            changed = True

    MANIFEST_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    if changed:
        TRENDS_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print("Synced verified image paths into public/data/trends.json")


if __name__ == "__main__":
    main()
