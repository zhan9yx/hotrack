#!/usr/bin/env python3
"""
Zero-token real product photograph fetcher for 好货风向标 (hotrack).

Strictly NO AI image generation. Fetches genuine e-commerce / web product photos
using public, zero-login endpoints in priority order:
  1. 1688 货源聚合页 (`https://www.1688.com/chanpin/-<GBK_HEX>.html`)
     Parses official schema.org JSON-LD (`ItemList` -> `Product`) directly from SSR HTML.
     Returns authentic 800x800 `cbu01.alicdn.com/img/ibank/` product images plus
     traceable `detail.1688.com/offer/<id>.html` source URLs.
  2. 360 图片 (`https://image.so.com/j`) fallback with watermark/stock domain filtering.
  3. Bing CN 图片 (`https://cn.bing.com/images/async`) fallback with e-commerce CDN boost.

Supports both `public/data/trends.json` and `public/data/archive/*.json` (automatically
skipping metadata files such as `archive/index.json` that do not contain a `products` list).
Downloads are validated by image magic bytes, resized/compressed to max 800px JPEG via
macOS `sips`, and tracked with `imageSourceUrl` for provenance.

NOTE: Does not modify `src/` and does not run `git push`.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import shutil
import ssl
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
TRENDS_PATH = ROOT / "public" / "data" / "trends.json"
ARCHIVE_DIR = ROOT / "public" / "data" / "archive"
DEFAULT_IMG_DIR = ROOT / "public" / "images" / "products"
LEGACY_MANIFEST_NAME = ".manifest.json"
SOURCES_SIDECAR_NAME = ".image_sources.json"

CN_TZ = timezone(timedelta(hours=8))
SSL_CTX = ssl.create_default_context()
BASE_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}

BLOCKED_HOST_KEYWORDS = (
    "shutterstock",
    "istockphoto",
    "gettyimages",
    "alamy",
    "dreamstime",
    "depositphotos",
    "123rf",
    "vcg.com",
    "58pic.com",
    "nipic.com",
    "ibaotu.com",
    "699pic.com",
    "tuchong.com",
    "hellorf.com",
    "quanjing.com",
    "huitu.com",
    "ooopic.com",
    "vecteezy",
    "freepik",
    "map.baidu",
    "amap.com",
    "openstreetmap",
)

ECOM_CDN_KEYWORDS = (
    "cbu01.alicdn.com",
    "img.alicdn.com",
    "360buyimg.com",
    "pddpic.com",
    "yiwugo.com",
    "suning.cn",
    "vipstatic.com",
)

JUNK_TITLE_PENALTIES = (
    "定做",
    "定制logo",
    "印logo",
    "代加工",
    "贴牌",
    "模具",
    "空盒",
    "说明书",
    "运费链接",
    "补差价",
    "定金",
    "展架",
    "宣传单",
    "地图",
    "海报",
    "示意图",
    "尺寸图",
    "批发价链接",
)

SUPPLY_JUNK_RE = re.compile(
    r"(定金|补差价|运费链接|专拍|加工定制|联系客服)"
)

SUPPLY_ANTI_BOT_RE = re.compile(
    r"(_____tmd_____|\"punish\"|/punish\?|x5secdata|captchacdn|rgv587_flag)",
    re.IGNORECASE,
)

ZODIAC_YEARS = {
    "鼠": "鼠年",
    "牛": "牛年",
    "虎": "虎年",
    "兔": "兔年",
    "龙": "龙年",
    "蛇": "蛇年",
    "马": "马年",
    "羊": "羊年",
    "猴": "猴年",
    "鸡": "鸡年",
    "狗": "狗年",
    "猪": "猪年",
}

STOP_TERMS = {
    "套装",
    "新款",
    "升级",
    "家用",
    "通用",
    "便携",
    "多功能",
    "两件装",
    "2件装",
    "2个装",
    "2根装",
    "1双装",
    "均码",
    "可选",
    "组合",
    "防滑",
    "加厚",
    "标准",
    "中号",
    "大号",
    "小号",
    "创意",
    "原创",
    "网红",
    "同款",
}


@dataclass
class PhotoCandidate:
    provider: str
    title: str
    image_url: str
    source_url: str
    query: str
    width: int = 0
    height: int = 0
    price: str = ""
    score: float = 0.0


def gbk_hex_encode(text: str) -> str:
    """Encode string into uppercase GBK hex (space -> 20) for www.1688.com/chanpin/-<HEX>.html."""
    cleaned = re.sub(r"[·•、，,。；;：:（）()【】\[\]/|]+", " ", text).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned.encode("gbk", errors="ignore").hex().upper()


def build_query_list(product: dict[str, Any]) -> list[str]:
    """Generate ordered search queries from sourcingKeywords and product name."""
    candidates: list[str] = []
    for kw in product.get("sourcingKeywords") or []:
        kw_s = str(kw).strip()
        if kw_s and kw_s not in candidates:
            candidates.append(kw_s)

    name = str(product.get("name") or "").strip()
    core_name = re.sub(r"[（(][^）)]*[）)]", "", name).strip()
    if core_name and core_name not in candidates:
        candidates.append(core_name)
    # Compact short query fallback (drop extra descriptors)
    if candidates:
        parts = candidates[0].split()
        if len(parts) >= 2:
            short = " ".join(parts[:2])
            if short not in candidates:
                candidates.append(short)
    return candidates[:4]


def extract_tokens(product: dict[str, Any]) -> tuple[list[str], list[str]]:
    """Return (primary_tokens, secondary_tokens) for candidate title scoring."""
    primary: list[str] = []
    secondary: list[str] = []

    def add_unique(target: list[str], tok: str) -> None:
        t = tok.strip().lower()
        if len(t) < 2 or t in STOP_TERMS:
            return
        if t not in primary and t not in secondary:
            target.append(t)

    kws = [str(k).strip() for k in (product.get("sourcingKeywords") or []) if str(k).strip()]
    if kws:
        for chunk in re.split(r"[\s·•、，,/（）()]+", kws[0]):
            if not chunk:
                continue
            add_unique(primary, chunk)
            for m in re.findall(r"[A-Za-z0-9]{2,}", chunk):
                add_unique(primary, m)
            # Extract 2-char Chinese segments from longer chunks
            for cn in re.findall(r"[\u4e00-\u9fff]{3,}", chunk):
                for i in range(0, len(cn) - 1, 2):
                    add_unique(primary, cn[i : i + 2])
                if len(cn) >= 4:
                    add_unique(secondary, cn[-2:])

    name_core = re.sub(r"[（(][^）)]*[）)]", "", str(product.get("name") or ""))
    for text in [name_core, *kws[1:]]:
        for chunk in re.split(r"[\s·•、，,/（）()]+", text):
            if not chunk:
                continue
            add_unique(secondary, chunk)
            for cn in re.findall(r"[\u4e00-\u9fff]{3,}", chunk):
                for i in range(0, len(cn) - 1, 2):
                    add_unique(secondary, cn[i : i + 2])

    return primary[:16], secondary[:20]


def is_blocked_url(url: str) -> bool:
    low = url.lower()
    return any(b in low for b in BLOCKED_HOST_KEYWORDS)


def score_candidate(cand: PhotoCandidate, product: dict[str, Any]) -> float:
    title_low = cand.title.lower()
    query_ctx = (str(product.get("name") or "") + " " + " ".join(product.get("sourcingKeywords") or [])).lower()
    primary, secondary = extract_tokens(product)

    score = 0.0
    for tok in primary:
        if tok in title_low:
            score += 3.5 if len(tok) >= 3 else 2.0
    for tok in secondary:
        if tok in title_low:
            score += 1.2

    # Disambiguate common 1688 neighbor categories
    if "粉扑" in query_ctx and "美妆蛋" not in query_ctx and "美妆蛋" in title_low:
        score -= 4.0
    if "气垫粉扑" in query_ctx and "气垫" in title_low and "粉扑" in title_low:
        score += 3.0
    if "硅胶烤盘" in query_ctx and "硅胶" not in title_low:
        score -= 4.0
    if "硅胶烤盘" in query_ctx and "分隔板" in title_low and "烤盘" not in title_low:
        score -= 4.0
    if "免粘贴" in query_ctx and "免粘" in title_low:
        score += 2.0
    if "羊年" in query_ctx or "2027" in query_ctx:
        if "2027" in title_low or "羊年" in title_low:
            score += 3.0
        for char, label in ZODIAC_YEARS.items():
            if char != "羊" and label in title_low:
                score -= 5.0
    if "抓夹" in query_ctx and "抓夹" not in title_low:
        score -= 3.5
    if "窗花" in query_ctx and "窗花" in title_low:
        score += 2.5
    if "福字" in query_ctx and "福字" in title_low:
        score += 1.5
    if "植绒" in query_ctx and "植绒" in title_low:
        score += 2.0

    for bad in JUNK_TITLE_PENALTIES:
        if bad in title_low:
            score -= 4.0

    # E-commerce CDN preference and clean dimension preference
    img_low = cand.image_url.lower()
    if any(cdn in img_low for cdn in ECOM_CDN_KEYWORDS):
        score += 1.5
    if cand.provider == "1688":
        score += 1.0
    if cand.width > 0 and cand.height > 0:
        if cand.width < 300 or cand.height < 300:
            score -= 10.0
        elif cand.width >= 500 and cand.height >= 500:
            score += 1.0
        ratio = cand.width / max(cand.height, 1)
        if 0.65 <= ratio <= 1.55:
            score += 0.8

    cand.score = round(score, 2)
    return cand.score


def normalize_url(url: str) -> str:
    u = html.unescape(url.strip())
    if u.startswith("//"):
        u = "https:" + u
    return u


def http_get_text(url: str, referer: str, timeout: int = 10) -> str | None:
    headers = {**BASE_HEADERS, "Referer": referer}
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=timeout, context=SSL_CTX) as resp:
            return resp.read().decode("utf-8", errors="ignore")
    except Exception as exc:
        print(f"[warn] GET failed ({url[:90]}): {exc}", file=sys.stderr)
        return None


def _parse_1688_ldjson_products(page_html: str, default_url: str) -> list[dict[str, Any]]:
    """Extract raw Product dicts from 1688 SSR application/ld+json ItemList blocks."""
    items: list[dict[str, Any]] = []
    for block in re.findall(r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', page_html, re.S):
        try:
            obj = json.loads(block)
        except Exception:
            continue
        graph = obj.get("@graph") if isinstance(obj, dict) else None
        if not isinstance(graph, list):
            continue
        for node in graph:
            if not isinstance(node, dict) or node.get("@type") != "ItemList":
                continue
            for li in node.get("itemListElement") or []:
                item = (li or {}).get("item") if isinstance(li, dict) else None
                if isinstance(item, dict):
                    items.append(item)
    return items


def _parse_numeric_price(raw_price: Any) -> float | None:
    if raw_price is None:
        return None
    s = str(raw_price).replace(",", "").replace("¥", "").replace("￥", "").strip()
    if not s:
        return None
    m = re.search(r"\d+(?:\.\d+)?", s)
    if not m:
        return None
    try:
        val = float(m.group(0))
    except ValueError:
        return None
    return val if val > 0 else None


def _percentile(sorted_vals: list[float], pct: float) -> float | None:
    if not sorted_vals:
        return None
    if len(sorted_vals) == 1:
        return round(sorted_vals[0], 2)
    pos = (len(sorted_vals) - 1) * pct
    lo = int(pos)
    hi = min(lo + 1, len(sorted_vals) - 1)
    frac = pos - lo
    return round(sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * frac, 2)


def _query_match_tokens(query: str) -> list[str]:
    tokens: list[str] = []
    seen: set[str] = set()
    for chunk in re.split(r"[\s·•、，,/（）()\[\]]+", query.strip()):
        if not chunk:
            continue
        low = chunk.lower()
        if len(low) == 2 and low not in STOP_TERMS and low not in seen:
            tokens.append(low)
            seen.add(low)
        for m in re.findall(r"[a-z0-9]{2,}", low):
            if m not in seen:
                tokens.append(m)
                seen.add(m)
        for cn in re.findall(r"[\u4e00-\u9fff]{3,}", low):
            for i in range(0, len(cn) - 1):
                seg = cn[i : i + 2]
                if seg not in STOP_TERMS and seg not in seen:
                    tokens.append(seg)
                    seen.add(seg)
    return tokens


def probe_1688_supply(query: str, timeout: int = 12) -> dict[str, Any]:
    """
    Zero-token 1688 wholesale supply probe reusing SSR application/ld+json.

    Returns price distribution & relevance counts without raising on network or anti-bot errors.
    """
    fetched_at = datetime.now(CN_TZ).isoformat(timespec="seconds")
    clean_query = str(query or "").strip()
    empty_res: dict[str, Any] = {
        "ok": False,
        "query": clean_query,
        "sampleCount": 0,
        "matchedCount": 0,
        "medianPrice": None,
        "p25Price": None,
        "p75Price": None,
        "fetchedAt": fetched_at,
    }
    if not clean_query:
        return empty_res

    hx = gbk_hex_encode(clean_query)
    if not hx:
        return empty_res

    url = f"https://www.1688.com/chanpin/-{hx}.html"
    headers = {**BASE_HEADERS, "Referer": "https://www.1688.com/"}
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=timeout, context=SSL_CTX) as resp:
            page_html = resp.read().decode("utf-8", errors="ignore")
    except Exception:
        return empty_res

    if not page_html or len(page_html) < 2000:
        return empty_res
    if "application/ld+json" not in page_html and SUPPLY_ANTI_BOT_RE.search(page_html):
        return empty_res

    raw_items = _parse_1688_ldjson_products(page_html, url)
    if not raw_items:
        return empty_res

    q_tokens = _query_match_tokens(clean_query)
    clean_prices: list[float] = []
    matched_prices: list[float] = []
    matched_count = 0

    for item in raw_items:
        title = str(item.get("name") or "").strip()
        if not title or SUPPLY_JUNK_RE.search(title):
            continue
        offers = item.get("offers") if isinstance(item.get("offers"), dict) else {}
        price = _parse_numeric_price(offers.get("price"))
        if price is None:
            price = _parse_numeric_price(offers.get("lowPrice"))
        if price is None or price <= 0.3:
            continue

        clean_prices.append(price)
        title_low = title.lower()
        hits = sum(1 for tok in q_tokens if tok in title_low) if q_tokens else 1
        needed = 1 if len(q_tokens) <= 2 else 2
        if hits >= needed:
            matched_count += 1
            matched_prices.append(price)

    price_pool = sorted(matched_prices if len(matched_prices) >= 3 else clean_prices)
    return {
        "ok": True,
        "query": clean_query,
        "sampleCount": len(raw_items),
        "matchedCount": matched_count,
        "medianPrice": _percentile(price_pool, 0.50),
        "p25Price": _percentile(price_pool, 0.25),
        "p75Price": _percentile(price_pool, 0.75),
        "fetchedAt": fetched_at,
    }


def fetch_1688_candidates(query: str) -> list[PhotoCandidate]:
    hx = gbk_hex_encode(query)
    if not hx:
        return []
    url = f"https://www.1688.com/chanpin/-{hx}.html"
    page_html = http_get_text(url, referer="https://www.1688.com/", timeout=12)
    if not page_html:
        return []

    out: list[PhotoCandidate] = []
    seen_imgs: set[str] = set()
    for item in _parse_1688_ldjson_products(page_html, url):
        img = normalize_url(str(item.get("image") or ""))
        title = str(item.get("name") or "").strip()
        offer_url = normalize_url(str(item.get("url") or url))
        offers = item.get("offers") if isinstance(item.get("offers"), dict) else {}
        price = str(offers.get("price") or "")
        if not img.startswith("http") or img in seen_imgs or is_blocked_url(img):
            continue
        # Avoid tiny resized thumbnails if present
        img = re.sub(r"_\d+x\d+q?\d*\.jpg$", "", img) if "_!!".encode() not in img.encode() else img
        seen_imgs.add(img)
        out.append(
            PhotoCandidate(
                provider="1688",
                title=title,
                image_url=img,
                source_url=offer_url,
                query=query,
                price=price,
            )
        )
    return out


def fetch_so_candidates(query: str) -> list[PhotoCandidate]:
    q = urllib.parse.quote(query)
    url = f"https://image.so.com/j?q={q}&sn=0&pn=15"
    raw = http_get_text(url, referer="https://image.so.com/", timeout=10)
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except Exception:
        return []
    out: list[PhotoCandidate] = []
    seen: set[str] = set()
    for it in data.get("list") or []:
        if not isinstance(it, dict):
            continue
        raw_img = normalize_url(str(it.get("img") or ""))
        thumb = normalize_url(str(it.get("thumb_bak") or it.get("thumb") or ""))
        # Upgrade alicdn _300x300q90.jpg thumbnails when safe
        img = re.sub(r"\.jpg_\d+x\d+q\d+\.jpg$", ".jpg", raw_img)
        if not img.startswith("http") or img in seen or is_blocked_url(img):
            img = thumb
        if not img.startswith("http") or img in seen or is_blocked_url(img):
            continue
        w = int(it.get("width") or 0) if str(it.get("width") or "").isdigit() else 0
        h = int(it.get("height") or 0) if str(it.get("height") or "").isdigit() else 0
        if (w and w < 300) or (h and h < 300):
            # Allow alicdn upgraded URL even if old thumb reported 300x300
            if not any(c in img.lower() for c in ("cbu01.alicdn.com", "img.alicdn.com")):
                continue
        title = re.sub(r"<[^>]+>", "", html.unescape(str(it.get("title") or ""))).strip()
        src_url = normalize_url(str(it.get("link") or img))
        if is_blocked_url(src_url):
            continue
        seen.add(img)
        out.append(
            PhotoCandidate(
                provider="so",
                title=title,
                image_url=img,
                source_url=src_url,
                query=query,
                width=w,
                height=h,
            )
        )
    return out


def fetch_bing_candidates(query: str) -> list[PhotoCandidate]:
    q = urllib.parse.quote(query)
    url = f"https://cn.bing.com/images/async?q={q}&first=0&count=15&mmasync=1"
    raw = http_get_text(url, referer="https://cn.bing.com/images", timeout=10)
    if not raw:
        return []
    out: list[PhotoCandidate] = []
    seen: set[str] = set()
    for m_str in re.findall(r'm="(\{[^"]+\})"', raw):
        try:
            obj = json.loads(html.unescape(m_str))
        except Exception:
            continue
        img = normalize_url(str(obj.get("murl") or ""))
        src_url = normalize_url(str(obj.get("purl") or img))
        title = str(obj.get("t") or "").strip()
        if not img.startswith("http") or img in seen or is_blocked_url(img) or is_blocked_url(src_url):
            continue
        seen.add(img)
        out.append(
            PhotoCandidate(
                provider="bing",
                title=title,
                image_url=img,
                source_url=src_url,
                query=query,
            )
        )
    return out


def is_valid_image_bytes(data: bytes) -> bool:
    if len(data) < 6000:
        return False
    if data[:3] == b"\xff\xd8\xff":  # JPEG
        return True
    if data[:8] == b"\x89PNG\r\n\x1a\n":  # PNG
        return True
    if data[:6] in (b"GIF87a", b"GIF89a"):  # GIF
        return True
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":  # WebP
        return True
    return False


def get_image_dimensions(path: Path) -> tuple[int, int]:
    if not shutil.which("sips"):
        return (0, 0)
    try:
        out = subprocess.check_output(
            ["sips", "-g", "pixelWidth", "-g", "pixelHeight", str(path)],
            stderr=subprocess.DEVNULL,
        ).decode("utf-8", errors="ignore")
        mw = re.search(r"pixelWidth:\s*(\d+)", out)
        mh = re.search(r"pixelHeight:\s*(\d+)", out)
        return (int(mw.group(1)) if mw else 0, int(mh.group(1)) if mh else 0)
    except Exception:
        return (0, 0)


def download_and_compress(cand: PhotoCandidate, dest: Path, max_dim: int = 800, quality: int = 78) -> tuple[bool, int, int]:
    referer_map = {
        "1688": "https://www.1688.com/",
        "so": "https://image.so.com/",
        "bing": "https://cn.bing.com/",
    }
    headers = {**BASE_HEADERS, "Referer": referer_map.get(cand.provider, "https://www.baidu.com/")}
    tmp = dest.with_suffix(".tmp.img")
    try:
        req = urllib.request.Request(cand.image_url, headers=headers)
        with urllib.request.urlopen(req, timeout=14, context=SSL_CTX) as resp:
            ctype = (resp.headers.get("Content-Type") or "").lower()
            if "text/html" in ctype or "application/json" in ctype:
                return (False, 0, 0)
            data = resp.read()
        if not is_valid_image_bytes(data):
            return (False, 0, 0)
        tmp.write_bytes(data)
        if shutil.which("sips"):
            subprocess.run(
                [
                    "sips",
                    "-s",
                    "format",
                    "jpeg",
                    "-s",
                    "formatOptions",
                    str(quality),
                    "-Z",
                    str(max_dim),
                    str(tmp),
                    "--out",
                    str(dest),
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=True,
            )
            tmp.unlink(missing_ok=True)
        else:
            tmp.replace(dest)

        if not dest.exists() or dest.stat().st_size < 6000:
            dest.unlink(missing_ok=True)
            return (False, 0, 0)
        w, h = get_image_dimensions(dest)
        if (w and w < 300) or (h and h < 300):
            dest.unlink(missing_ok=True)
            return (False, 0, 0)
        return (True, w, h)
    except Exception:
        tmp.unlink(missing_ok=True)
        return (False, 0, 0)


def find_ranked_candidates(product: dict[str, Any], source: str) -> list[PhotoCandidate]:
    queries = build_query_list(product)
    providers = ["1688", "so", "bing"] if source == "auto" else [source]
    fetchers = {
        "1688": fetch_1688_candidates,
        "so": fetch_so_candidates,
        "bing": fetch_bing_candidates,
    }

    for prov in providers:
        fn = fetchers[prov]
        collected: list[PhotoCandidate] = []
        seen_img: set[str] = set()
        for q in queries[:2]:
            for cand in fn(q):
                if cand.image_url not in seen_img:
                    seen_img.add(cand.image_url)
                    score_candidate(cand, product)
                    collected.append(cand)
            if collected:
                # One query already yielded a healthy pool; stop unless best score is weak
                best_s = max(c.score for c in collected)
                if best_s >= 5.0:
                    break
        if collected:
            collected.sort(key=lambda c: c.score, reverse=True)
            return collected
    return []


def collect_data_files(include_archive: bool) -> list[Path]:
    files: list[Path] = []
    if TRENDS_PATH.exists():
        files.append(TRENDS_PATH)
    if include_archive and ARCHIVE_DIR.exists():
        for p in sorted(ARCHIVE_DIR.glob("*.json")):
            if p.name == "index.json":
                continue
            files.append(p)
    return files


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch real product reference photos (zero-token, no AI).")
    parser.add_argument("--source", choices=["auto", "1688", "so", "bing"], default="auto")
    parser.add_argument("--only", help="Comma-separated product IDs to process")
    parser.add_argument("--limit", type=int, default=0, help="Max products to fetch (0 = unlimited)")
    parser.add_argument("--candidate-index", type=int, default=0, help="Start from Nth ranked candidate")
    parser.add_argument("--force", action="store_true", help="Re-fetch even if local .jpg already exists")
    parser.add_argument("--dry-run", action="store_true", help="Search and score only; do not write files")
    parser.add_argument("--no-archive", action="store_true", help="Only process public/data/trends.json")
    parser.add_argument("--out-dir", help="Write downloaded images to a custom folder instead of public/images/products")
    parser.add_argument("--delay", type=float, default=0.35, help="Seconds to sleep between live product lookups")
    parser.add_argument("--quality", type=int, default=78, help="JPEG compression quality for sips (default: 78)")
    parser.add_argument("--max-dim", type=int, default=800, help="Max pixel width/height for sips (default: 800)")
    args = parser.parse_args()

    only_ids = {x.strip() for x in args.only.split(",") if x.strip()} if args.only else None
    custom_out = Path(args.out_dir).resolve() if args.out_dir else None
    img_dir = custom_out or DEFAULT_IMG_DIR
    if not args.dry_run:
        img_dir.mkdir(parents=True, exist_ok=True)

    legacy_manifest_path = img_dir / LEGACY_MANIFEST_NAME
    sources_sidecar_path = img_dir / SOURCES_SIDECAR_NAME

    legacy_manifest: dict[str, str] = (
        json.loads(legacy_manifest_path.read_text(encoding="utf-8"))
        if (not custom_out and legacy_manifest_path.exists())
        else {}
    )
    sources_sidecar: dict[str, dict[str, Any]] = (
        json.loads(sources_sidecar_path.read_text(encoding="utf-8"))
        if sources_sidecar_path.exists()
        else {}
    )

    data_files = collect_data_files(include_archive=not args.no_archive)
    if not data_files:
        print("[err] no data files found under public/data/", file=sys.stderr)
        return 1

    now_str = datetime.now(CN_TZ).strftime("%Y-%m-%d %H:%M")
    fetched_cache: dict[tuple[str, str], dict[str, Any]] = {}
    fetched_count = 0
    skipped_count = 0
    failed_count = 0

    for df in data_files:
        try:
            payload = json.loads(df.read_text(encoding="utf-8"))
        except Exception as exc:
            print(f"[warn] skip unreadable JSON {df}: {exc}", file=sys.stderr)
            continue
        products = payload.get("products")
        if not isinstance(products, list):
            continue

        file_changed = False
        print(f"\n=== Processing {df.relative_to(ROOT)} ({len(products)} products) ===")
        for prod in products:
            if not isinstance(prod, dict) or not prod.get("id") or not prod.get("name"):
                continue
            pid = str(prod["id"])
            pname = str(prod["name"])
            if only_ids and pid not in only_ids:
                continue

            target = img_dir / f"{pid}.jpg"
            rel_path = f"./images/products/{pid}.jpg"
            cache_key = (pid, pname)

            # Reuse already fetched result across trends.json and archive/*.json
            if cache_key in fetched_cache:
                meta = fetched_cache[cache_key]
                if not custom_out:
                    if prod.get("image") != rel_path:
                        prod["image"] = rel_path
                        file_changed = True
                    if prod.get("imageSourceUrl") != meta["imageSourceUrl"]:
                        prod["imageSourceUrl"] = meta["imageSourceUrl"]
                        file_changed = True
                continue

            existing_ok = (
                target.exists()
                and target.stat().st_size >= 6000
                and (not legacy_manifest.get(pid) or legacy_manifest.get(pid) == pname)
            )
            if existing_ok and not args.force:
                skipped_count += 1
                known_src = (sources_sidecar.get(pid) or {}).get("imageSourceUrl")
                if not custom_out and not args.dry_run:
                    if prod.get("image") != rel_path:
                        prod["image"] = rel_path
                        file_changed = True
                    if known_src and prod.get("imageSourceUrl") != known_src:
                        prod["imageSourceUrl"] = known_src
                        file_changed = True
                continue

            if args.limit and fetched_count >= args.limit:
                continue

            ranked = find_ranked_candidates(prod, args.source)
            if not ranked:
                print(f"[miss] {pid} ({pname}) — no candidates found", file=sys.stderr)
                failed_count += 1
                continue

            if args.dry_run:
                top = ranked[min(args.candidate_index, len(ranked) - 1)]
                print(
                    f"[dry] {pid:14s} | {top.provider:4s} | score={top.score:5.1f} | "
                    f"n={len(ranked):2d} | {top.title[:34]} | src={top.source_url}"
                )
                fetched_count += 1
                fetched_cache[cache_key] = {"imageSourceUrl": top.source_url}
                if args.delay > 0:
                    time.sleep(args.delay)
                continue

            picked: PhotoCandidate | None = None
            dims = (0, 0)
            for cand in ranked[args.candidate_index : args.candidate_index + 8]:
                ok, w, h = download_and_compress(cand, target, max_dim=args.max_dim, quality=args.quality)
                if ok:
                    picked = cand
                    dims = (w, h)
                    break

            if not picked:
                print(f"[fail] {pid} ({pname}) — all candidate downloads failed", file=sys.stderr)
                failed_count += 1
                continue

            size_kb = target.stat().st_size // 1024
            print(
                f"[ok] {pid:14s} | {picked.provider:4s} | {dims[0]}x{dims[1]} {size_kb:3d}KB | "
                f"score={picked.score:5.1f} | {picked.title[:34]} | src={picked.source_url}"
            )
            meta = {
                "name": pname,
                "image": rel_path,
                "imageUrl": picked.image_url,
                "imageSourceUrl": picked.source_url,
                "provider": picked.provider,
                "offerTitle": picked.title,
                "offerPrice": picked.price,
                "query": picked.query,
                "score": picked.score,
                "width": dims[0],
                "height": dims[1],
                "updatedAt": now_str,
            }
            sources_sidecar[pid] = meta
            fetched_cache[cache_key] = meta
            fetched_count += 1

            if not custom_out:
                prod["image"] = rel_path
                prod["imageSourceUrl"] = picked.source_url
                legacy_manifest[pid] = pname
                file_changed = True

            if args.delay > 0:
                time.sleep(args.delay)

        if file_changed and not args.dry_run and not custom_out:
            df.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"[saved] updated image/imageSourceUrl in {df.relative_to(ROOT)}")

    if not args.dry_run:
        sources_sidecar_path.write_text(json.dumps(sources_sidecar, ensure_ascii=False, indent=2), encoding="utf-8")
        if not custom_out:
            legacy_manifest_path.write_text(json.dumps(legacy_manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\nSummary: fetched={fetched_count}, skipped={skipped_count}, failed={failed_count}")
    return 0 if failed_count == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
