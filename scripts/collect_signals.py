#!/usr/bin/env python3
"""
Fetch live, zero-login domestic Chinese hot-trend & buyer-search signals
from verified public channels for 好货风向标.
Output: scripts/raw_signals.json (and prints summary).
"""

from __future__ import annotations

import json
import ssl
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

CN_TZ = timezone(timedelta(hours=8))
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "zh-CN,zh;q=0.9",
}
SSL_CTX = ssl.create_default_context()


def fetch_json(url: str, timeout: int = 10) -> dict | list | None:
    try:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=timeout, context=SSL_CTX) as resp:
            raw = resp.read().decode("utf-8", errors="ignore")
            return json.loads(raw)
    except Exception as exc:
        print(f"[warn] fetch failed for {url}: {exc}", file=sys.stderr)
        return None


def collect_douyin() -> list[str]:
    data = fetch_json("https://www.iesdouyin.com/web/api/v2/hotsearch/billboard/word/")
    if not isinstance(data, dict):
        return []
    words = [item.get("word", "").strip() for item in data.get("word_list", [])]
    return [w for w in words if w][:15]


def collect_baidu(tab: str = "realtime") -> list[str]:
    data = fetch_json(f"https://top.baidu.com/api/board?platform=wise&tab={tab}")
    if not isinstance(data, dict):
        return []
    out: list[str] = []
    for card in data.get("data", {}).get("cards", []):
        for group in card.get("content", []):
            for item in group.get("content", []):
                word = (item.get("word") or item.get("query") or "").strip()
                if word and word not in out:
                    out.append(word)
    return out[:15]


def collect_toutiao() -> list[str]:
    data = fetch_json("https://www.toutiao.com/hot-event/hot-board/?origin=toutiao_pc")
    if not isinstance(data, dict):
        return []
    titles = [item.get("Title", "").strip() for item in data.get("data", [])]
    return [t for t in titles if t][:15]


def collect_bilibili_hot() -> list[str]:
    out: list[str] = []
    data = fetch_json("https://s.search.bilibili.com/main/hotword")
    if isinstance(data, dict):
        for item in data.get("list", []):
            kw = (item.get("show_name") or item.get("keyword") or "").strip()
            if kw and kw not in out:
                out.append(kw)
    if len(out) < 8:
        pop = fetch_json("https://api.bilibili.com/x/web-interface/popular?ps=12&pn=1")
        if isinstance(pop, dict):
            for item in pop.get("data", {}).get("list", []):
                title = (item.get("title") or "").strip()
                if title and title not in out:
                    out.append(title)
    return out[:12]


def collect_taobao_buyer_suggestions() -> list[str]:
    seeds = ["厨房神器", "收纳", "保暖", "年货", "小红书同款", "宠物用品", "美妆工具"]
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
    return out[:20]


def collect_qq_news() -> list[str]:
    data = fetch_json("https://r.inews.qq.com/gw/event/hot_ranking_list?page_size=15")
    if not isinstance(data, dict):
        return []
    out: list[str] = []
    for block in data.get("idlist", []):
        for item in block.get("newslist", []):
            title = (item.get("title") or "").strip()
            if title and "每10分钟更新一次" not in title and title not in out:
                out.append(title)
    return out[:12]


def main() -> None:
    now_str = datetime.now(CN_TZ).strftime("%Y-%m-%d %H:%M")
    channels = [
        {
            "channel": "淘宝买家热搜联想",
            "focus": "真实买家正在搜索的日用、收纳、保暖、年货与小红书同款词",
            "updatedAt": now_str,
            "keywords": collect_taobao_buyer_suggestions(),
        },
        {
            "channel": "抖音全站热榜",
            "focus": "短视频爆火话题、节令穿搭与视觉种草风向",
            "updatedAt": now_str,
            "keywords": collect_douyin(),
        },
        {
            "channel": "百度民生热搜",
            "focus": "全国降温、居家民生与节庆刚需搜索",
            "updatedAt": now_str,
            "keywords": collect_baidu("livelihood") or collect_baidu("realtime"),
        },
        {
            "channel": "今日头条热榜",
            "focus": "大众家庭消费、居家实用与节令生活热点",
            "updatedAt": now_str,
            "keywords": collect_toutiao(),
        },
        {
            "channel": "B站热搜与热门",
            "focus": "年轻群体桌面好物、文创手工与宠物消费兴趣",
            "updatedAt": now_str,
            "keywords": collect_bilibili_hot(),
        },
        {
            "channel": "腾讯新闻热榜",
            "focus": "全网热点与节日出行消费动向",
            "updatedAt": now_str,
            "keywords": collect_qq_news(),
        },
    ]

    active_channels = [c for c in channels if c["keywords"]]
    payload = {
        "collectedAt": now_str,
        "totalChannels": len(active_channels),
        "channels": active_channels,
    }

    out_file = Path(__file__).resolve().parent / "raw_signals.json"
    out_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Collected {len(active_channels)} live domestic channels -> {out_file}")
    for c in active_channels:
        print(f"  - {c['channel']}: {len(c['keywords'])} 条 ({' / '.join(c['keywords'][:4])})")


if __name__ == "__main__":
    main()
