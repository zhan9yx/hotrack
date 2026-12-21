#!/usr/bin/env python3
"""
Collect live, zero-login signals from BOTH domestic Chinese platforms/forums AND
overseas communities (Reddit, X/Twitter trends, Google Trends SEA/TW, Product Hunt),
plus real-time CNY exchange rates for Shopee multi-market pricing accuracy.

Output: scripts/raw_signals.json
"""

from __future__ import annotations

import html
import json
import re
import ssl
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

CN_TZ = timezone(timedelta(hours=8))
BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}
SSL_CTX = ssl.create_default_context()


def fetch_text(url: str, timeout: int = 10) -> str | None:
    try:
        req = urllib.request.Request(url, headers=BROWSER_HEADERS)
        with urllib.request.urlopen(req, timeout=timeout, context=SSL_CTX) as resp:
            return resp.read().decode("utf-8", errors="ignore")
    except Exception as exc:
        print(f"[warn] fetch failed ({url}): {exc}", file=sys.stderr)
        return None


def fetch_json(url: str, timeout: int = 10) -> dict | list | None:
    raw = fetch_text(url, timeout=timeout)
    if not raw:
        return None
    try:
        return json.loads(raw)
    except Exception:
        return None


# ---------------- Domestic Platforms & Forums ----------------

def collect_taobao_suggestions() -> list[str]:
    seeds = ["厨房神器", "收纳", "保暖", "年货", "小红书同款", "宠物用品", "美妆工具", "桌面好物"]
    out: list[str] = []
    for seed in seeds:
        url = "https://suggest.taobao.com/sug?code=utf-8&q=" + urllib.parse.quote(seed)
        data = fetch_json(url, timeout=6)
        if isinstance(data, dict):
            for entry in data.get("result", [])[:4]:
                if isinstance(entry, list) and entry:
                    kw = str(entry[0]).strip()
                    if kw and kw not in out:
                        out.append(kw)
    return out[:24]


def collect_douyin() -> list[str]:
    data = fetch_json("https://www.iesdouyin.com/web/api/v2/hotsearch/billboard/word/")
    if not isinstance(data, dict):
        return []
    return [item.get("word", "").strip() for item in data.get("word_list", []) if item.get("word")][:15]


def collect_baidu(tab: str = "livelihood") -> list[str]:
    data = fetch_json(f"https://top.baidu.com/api/board?platform=wise&tab={tab}")
    if not isinstance(data, dict):
        return []
    out: list[str] = []
    for card in data.get("data", {}).get("cards", []):
        for group in card.get("content", []):
            for item in group.get("content", []):
                w = (item.get("word") or item.get("query") or "").strip()
                if w and w not in out:
                    out.append(w)
    return out[:15]


def collect_toutiao() -> list[str]:
    data = fetch_json("https://www.toutiao.com/hot-event/hot-board/?origin=toutiao_pc")
    if not isinstance(data, dict):
        return []
    return [item.get("Title", "").strip() for item in data.get("data", []) if item.get("Title")][:15]


def collect_bilibili() -> list[str]:
    out: list[str] = []
    data = fetch_json("https://s.search.bilibili.com/main/hotword")
    if isinstance(data, dict):
        for item in data.get("list", []):
            kw = (item.get("show_name") or item.get("keyword") or "").strip()
            if kw and kw not in out:
                out.append(kw)
    return out[:12]


def collect_sspai() -> list[str]:
    url = (
        "https://sspai.com/api/v1/article/tag/page/get?"
        "limit=12&offset=0&tag=%E7%83%AD%E9%97%A8%E6%96%87%E7%AB%A0&released=false"
    )
    data = fetch_json(url)
    if not isinstance(data, dict):
        return []
    return [it.get("title", "").strip() for it in data.get("data", []) if it.get("title")][:10]


def collect_v2ex() -> list[str]:
    data = fetch_json("https://www.v2ex.com/api/topics/hot.json")
    if not isinstance(data, list):
        return []
    return [it.get("title", "").strip() for it in data if isinstance(it, dict) and it.get("title")][:10]


def collect_douban_goodies() -> list[str]:
    out: list[str] = []
    for q in ["好物", "收纳", "居家"]:
        url = "https://www.douban.com/j/search_suggest?q=" + urllib.parse.quote(q)
        data = fetch_json(url, timeout=6)
        if isinstance(data, dict):
            for w in data.get("words", [])[:5]:
                ws = str(w).strip()
                if ws and ws not in out:
                    out.append(ws)
    return out[:12]


# ---------------- Overseas Forums, X Trends & SEA Search ----------------

def collect_reddit_communities() -> list[str]:
    """Pull moderated, high-signal product/home/SEA shopping Reddit threads via Arctic Shift."""
    subs = ["BuyItForLife", "organization", "CleaningTips", "AsianBeauty", "ShopeePH"]
    out: list[str] = []
    for sub in subs:
        url = f"https://arctic-shift.photon-reddit.com/api/posts/search?subreddit={sub}&limit=6&sort=desc"
        data = fetch_json(url, timeout=9)
        if not isinstance(data, dict):
            continue
        for post in data.get("data", []):
            if post.get("over_18"):
                continue
            title = html.unescape(str(post.get("title", "")).strip())
            if title and len(title) >= 8:
                out.append(f"[r/{sub}] {title[:90]}")
    return out[:18]


def collect_x_trends() -> list[str]:
    """Collect X (Twitter) live trending topics in Malaysia, Singapore & Worldwide."""
    out: list[str] = []
    for region, path in [("马来", "malaysia/"), ("新加坡", "singapore/"), ("全球", "")]:
        raw = fetch_text(f"https://trends24.in/{path}", timeout=9)
        if not raw:
            continue
        links = re.findall(r'href="https://twitter\.com/search\?q=[^"]+"[^>]*>([^<]+)</a>', raw)
        if not links:
            links = re.findall(r'class="trend-name"[^>]*>(?:<a[^>]*>)?([^<]+)', raw)
        seen = 0
        for item in links:
            clean = html.unescape(item).strip()
            if clean and clean not in out:
                out.append(f"[{region} X] {clean}")
                seen += 1
            if seen >= 5:
                break
    return out[:15]


def collect_google_trends_sea() -> list[str]:
    """Collect Google Trends daily RSS across Taiwan, Malaysia & Singapore."""
    out: list[str] = []
    for label, geo in [("台湾", "TW"), ("马来", "MY"), ("新加坡", "SG")]:
        raw = fetch_text(f"https://trends.google.com/trending/rss?geo={geo}", timeout=9)
        if not raw:
            continue
        try:
            root = ET.fromstring(raw)
            count = 0
            for el in root.findall(".//item/title"):
                if el.text:
                    t = el.text.strip()
                    if t:
                        out.append(f"[{label}热搜] {t}")
                        count += 1
                    if count >= 5:
                        break
        except Exception:
            continue
    return out[:15]


def collect_product_hunt() -> list[str]:
    raw = fetch_text("https://www.producthunt.com/feed", timeout=9)
    if not raw:
        return []
    out: list[str] = []
    try:
        root = ET.fromstring(raw)
        ns = {"atom": "http://www.w3.org/2005/Atom"}
        entries = root.findall("atom:entry", ns) or root.findall(".//item")
        for entry in entries[:10]:
            title_el = entry.find("atom:title", ns) if entry.find("atom:title", ns) is not None else entry.find("title")
            if title_el is not None and title_el.text:
                out.append(title_el.text.strip())
    except Exception:
        pass
    return out[:10]


def collect_exchange_rates() -> dict[str, float]:
    """Fetch live CNY -> TWD / MYR / SGD / PHP / THB exchange rates with safe fallback."""
    fallback = {"TW": 4.46, "MY": 0.61, "SG": 0.186, "PH": 8.05, "TH": 4.76}
    data = fetch_json("https://open.er-api.com/v6/latest/CNY", timeout=9)
    if not isinstance(data, dict) or data.get("result") != "success":
        return fallback
    rates = data.get("rates", {})
    mapping = {"TW": "TWD", "MY": "MYR", "SG": "SGD", "PH": "PHP", "TH": "THB"}
    out = {}
    for code, curr in mapping.items():
        val = rates.get(curr)
        out[code] = round(float(val), 4) if val else fallback[code]
    return out


def main() -> None:
    now_str = datetime.now(CN_TZ).strftime("%Y-%m-%d %H:%M")

    channels = [
        # Domestic platforms & forums
        {
            "id": "taobao",
            "region": "domestic",
            "channel": "淘宝买家热搜",
            "focus": "真实消费者搜索的居家收纳、保暖、年货与小红书同款长尾词",
            "updatedAt": now_str,
            "keywords": collect_taobao_suggestions(),
        },
        {
            "id": "douyin",
            "region": "domestic",
            "channel": "抖音热榜",
            "focus": "短视频爆款与节令生活话题",
            "updatedAt": now_str,
            "keywords": collect_douyin(),
        },
        {
            "id": "baidu",
            "region": "domestic",
            "channel": "百度民生热搜",
            "focus": "全国天气降温、节气年货与居家需求",
            "updatedAt": now_str,
            "keywords": collect_baidu("livelihood") or collect_baidu("realtime"),
        },
        {
            "id": "toutiao",
            "region": "domestic",
            "channel": "今日头条热榜",
            "focus": "家庭实用生活与大众消费热点",
            "updatedAt": now_str,
            "keywords": collect_toutiao(),
        },
        {
            "id": "bilibili",
            "region": "domestic",
            "channel": "B站热搜",
            "focus": "年轻人群桌面、文创、解压与宠物兴趣消费",
            "updatedAt": now_str,
            "keywords": collect_bilibili(),
        },
        {
            "id": "domestic_forums",
            "region": "domestic",
            "channel": "国内社区论坛（少数派 / V2EX / 豆瓣好物）",
            "focus": "真实买家评测口碑、桌面改造与高复购日用好物讨论",
            "updatedAt": now_str,
            "keywords": (collect_sspai()[:5] + collect_douban_goodies()[:5] + collect_v2ex()[:4]),
        },
        # Overseas forums & social trends
        {
            "id": "reddit",
            "region": "global",
            "channel": "Reddit 好物与东南亚购物社区",
            "focus": "海外真实买家求推荐与复购口碑（耐用居家、清洁收纳、美妆、虾皮好物）",
            "updatedAt": now_str,
            "keywords": collect_reddit_communities(),
        },
        {
            "id": "x_trends",
            "region": "global",
            "channel": "X (Twitter) 东南亚与全球热搜",
            "focus": "马来西亚、新加坡及全球社媒正在刷屏的节庆与流行话题",
            "updatedAt": now_str,
            "keywords": collect_x_trends(),
        },
        {
            "id": "google_trends_sea",
            "region": "global",
            "channel": "东南亚与台湾地区搜索风向",
            "focus": "台湾、马来西亚、新加坡当地民众实时搜索的应季商品与节庆词",
            "updatedAt": now_str,
            "keywords": collect_google_trends_sea(),
        },
        {
            "id": "product_hunt",
            "region": "global",
            "channel": "海外新品灵感社区（Product Hunt）",
            "focus": "海外最新创意桌面与效率小物趋势",
            "updatedAt": now_str,
            "keywords": collect_product_hunt(),
        },
    ]

    active_channels = [c for c in channels if c["keywords"]]
    fx_rates = collect_exchange_rates()

    payload = {
        "collectedAt": now_str,
        "exchangeRates": fx_rates,
        "totalChannels": len(active_channels),
        "channels": active_channels,
    }

    out_file = Path(__file__).resolve().parent / "raw_signals.json"
    out_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Collected {len(active_channels)} live domestic + global channels -> {out_file}")
    print(f"Live CNY FX rates: {fx_rates}")
    for c in active_channels:
        print(f"  - [{c['region']}] {c['channel']}: {len(c['keywords'])} 条")


if __name__ == "__main__":
    main()
