#!/usr/bin/env python3
"""
Collect live, zero-login signals from domestic Chinese platforms/forums AND
overseas communities (Reddit, X/Twitter trends, Google Trends SEA/TW, Product Hunt),
plus real-time CNY exchange rates for Shopee multi-market pricing accuracy.

Outputs:
  - scripts/raw_signals.json     (full raw snapshot with source URLs)
  - scripts/signals_compact.txt  (<= 1.5 KB filtered e-commerce digest for low-token Delta LLM calls)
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

MAX_COMPACT_BYTES = 1500

# Keywords indicating consumer, home, kitchen, gift, festive, apparel, beauty, pet, or organizer intent
CONSUMER_ALLOW_RE = re.compile(
    r"(厨房|收纳|保鲜|沥水|锅盖|削皮|开罐|炸锅|烘焙|餐具|杯|奶茶|饭盒|保温|清洁|除油|除垢|水垢|刷|海绵|抹布|湿巾|"
    r"保暖|挡风|护膝|毛绒|羊羔绒|手套|围巾|袜|披风|羽绒|穿搭|发夹|抓夹|发饰|卷发|发圈|化妆|粉扑|美妆|护肤|包|挂件|钥匙扣|礼盒|礼物|"
    r"年货|羊年|春节|新年|元旦|跨年|冬至|饺子|补冬|春联|窗花|红包|日历|台历|桌面|文具|笔袋|抱枕|毯|宅家|好物|小物|宠物|猫|狗|盲盒|周边|"
    r"kitchen|storage|organiz|clean|stain|drain|fridge|pantry|drawer|opener|peeler|silicone|air.?fryer|"
    r"rack|hook|no.?drill|rental|gift|winter|christmas|holiday|cny|lunar|new.?year|goat|bag|pouch|leather|"
    r"makeup|puff|skincare|beauty|hair|clip|shopee|desk|cozy|pet|cat|dog|lamp|noise|mildew|residue|brush|sponge)",
    re.IGNORECASE,
)

# Noise terms (politics, sports, crime, gossip, pure stock/macro/AI-coding chatter)
NOISE_BLOCK_RE = re.compile(
    r"(去世|被查|被判|无期|贪|省委|党中央|总统|总理|辞职|特朗普|以色列|伊朗|海峡|油轮|金融\s*危機|房价|股票|ETF|定投|纳指|"
    r"阿森纳|曼联|勇士|雄鹿|篮协|夺冠|击败|逆转|点球|哈兰德|石宇奇|吴宜泽|周跃龙|BLG|离队|复联|扮演者|领奖|偷感|认亲|被拐|尸液|赔偿|黄子佼|"
    r"清退|网约车|谣言|撞车|深蹲|住院|交通事故|逆行|暴跌|臭车|野生豹子|Anthropic|DeepSeek|Supabase|CLI|MCP|SEO|Raycast|"
    r"UMNO|deposit insurance|micron|football|soccer|macarthur|mariners|election|parliament|鸡绒|2084年|贵阳和科技|科技一起过节|保暖外套|保暖裤)",
    re.IGNORECASE,
)

CHANNEL_URLS = {
    "taobao": "https://www.taobao.com/",
    "douyin": "https://www.douyin.com/hot",
    "baidu": "https://top.baidu.com/board?tab=livelihood",
    "toutiao": "https://www.toutiao.com/",
    "bilibili": "https://www.bilibili.com/v/popular/all",
    "domestic_forums": "https://sspai.com/",
    "reddit": "https://www.reddit.com/r/BuyItForLife/",
    "x_trends": "https://trends24.in/malaysia/",
    "google_trends_sea": "https://trends.google.com/trending?geo=TW",
    "product_hunt": "https://www.producthunt.com/",
}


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
            title_el = (
                entry.find("atom:title", ns)
                if entry.find("atom:title", ns) is not None
                else entry.find("title")
            )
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


# ---------------- Compact E-commerce Signal Compressor ----------------

def _clean_kw(text: str, max_chars: int = 50) -> str:
    t = re.sub(r"\s+", " ", text).replace("—", " ").replace("——", " ").strip()
    t = t.replace("[r/BuyItForLife]", "[BIFL]").replace("[r/organization]", "[org]").replace("[r/CleaningTips]", "[clean]").replace("[r/AsianBeauty]", "[AB]").replace("[r/ShopeePH]", "[SP]")
    if len(t) > max_chars:
        t = t[: max_chars - 1].rstrip() + "…"
    return t


def _filter_ecommerce_keywords(channel_id: str, keywords: list[str], limit: int) -> list[str]:
    """Screen out gossip/politics/sports/coding noise and keep actionable product terms."""
    kept: list[str] = []
    seen_lower: set[str] = set()
    generic_skip = {
        "好物", "好物组", "好物评测小组", "好物GOOOOD", "收纳柜", "厨房神器大全",
        "年货小店铺的小店18", "年货买买买", "宠物用品旗舰店", "宠物用品收纳柜", "保暖衣",
    }
    for raw in keywords:
        kw = _clean_kw(raw)
        if not kw or kw in generic_skip or NOISE_BLOCK_RE.search(kw):
            continue
        # Taobao suggestions are already product-focused; other channels require consumer keyword match
        if channel_id != "taobao" and not CONSUMER_ALLOW_RE.search(kw):
            continue
        norm = kw.lower()
        if norm in seen_lower:
            continue
        seen_lower.add(norm)
        kept.append(kw)
        if len(kept) >= limit:
            break
    return kept


def build_compact_digest(payload: dict) -> str:
    """Create a denoised <= 1.5 KB UTF-8 digest with real source URLs for Delta LLM enrichment."""
    fx = payload.get("exchangeRates", {})
    fx_line = f"FX(1CNY): TW={fx.get('TW')} MY={fx.get('MY')} SG={fx.get('SG')} PH={fx.get('PH')} TH={fx.get('TH')}"
    lines = [
        f"DATE: {payload.get('collectedAt', '')} (Asia/Shanghai)",
        fx_line,
    ]
    per_channel_limit = {
        "taobao": 12,
        "douyin": 4,
        "baidu": 2,
        "toutiao": 2,
        "bilibili": 2,
        "domestic_forums": 2,
        "reddit": 6,
        "x_trends": 2,
        "google_trends_sea": 2,
        "product_hunt": 2,
    }
    short_labels = {
        "taobao": "淘宝",
        "douyin": "抖音",
        "baidu": "百度",
        "toutiao": "头条",
        "bilibili": "B站",
        "domestic_forums": "少数派/豆瓣",
        "reddit": "Reddit",
        "x_trends": "X趋势",
        "google_trends_sea": "新马台搜索",
        "product_hunt": "PH",
    }

    for ch in payload.get("channels", []):
        cid = ch.get("id", "")
        lim = per_channel_limit.get(cid, 3)
        filtered = _filter_ecommerce_keywords(cid, ch.get("keywords", []), lim)
        if not filtered:
            continue
        url = ch.get("sourceUrl") or CHANNEL_URLS.get(cid, "")
        tag = short_labels.get(cid, ch.get("channel", cid))
        region = "CN" if ch.get("region") == "domestic" else "GL"
        line = f"[{region}|{tag}] {'; '.join(filtered)} | {url}"
        lines.append(line)

    # Strictly enforce <= MAX_COMPACT_BYTES UTF-8
    compact = "\n".join(lines).strip()
    while len(compact.encode("utf-8")) > MAX_COMPACT_BYTES and len(lines) > 2:
        # Trim the last item from the longest content line first
        longest_idx = max(range(2, len(lines)), key=lambda i: len(lines[i].encode("utf-8")))
        parts = lines[longest_idx].split(" | ")
        head_items = parts[0].split("] ", 1)
        if len(head_items) == 2:
            items = [x for x in head_items[1].split("; ") if x]
            if len(items) > 1:
                items.pop()
                lines[longest_idx] = f"{head_items[0]}] {'; '.join(items)} | {parts[-1]}"
            else:
                lines.pop(longest_idx)
        else:
            lines.pop(longest_idx)
        compact = "\n".join(lines).strip()

    return compact + "\n"


def write_compact_from_raw(raw_path: Path, compact_path: Path) -> str:
    payload = json.loads(raw_path.read_text(encoding="utf-8"))
    compact = build_compact_digest(payload)
    compact_path.write_text(compact, encoding="utf-8")
    return compact


def main() -> None:
    if "--compact-only" in sys.argv:
        scripts_dir = Path(__file__).resolve().parent
        raw_file = scripts_dir / "raw_signals.json"
        compact_file = scripts_dir / "signals_compact.txt"
        compact = write_compact_from_raw(raw_file, compact_file)
        print(f"Generated compact digest ({len(compact.encode('utf-8'))} bytes) -> {compact_file}")
        return

    now_str = datetime.now(CN_TZ).strftime("%Y-%m-%d %H:%M")

    channels = [
        # Domestic platforms & forums
        {
            "id": "taobao",
            "region": "domestic",
            "channel": "淘宝买家热搜",
            "sourceUrl": CHANNEL_URLS["taobao"],
            "focus": "真实消费者搜索的居家收纳、保暖、年货与小红书同款长尾词",
            "updatedAt": now_str,
            "keywords": collect_taobao_suggestions(),
        },
        {
            "id": "douyin",
            "region": "domestic",
            "channel": "抖音热榜",
            "sourceUrl": CHANNEL_URLS["douyin"],
            "focus": "短视频爆款与节令生活话题",
            "updatedAt": now_str,
            "keywords": collect_douyin(),
        },
        {
            "id": "baidu",
            "region": "domestic",
            "channel": "百度民生热搜",
            "sourceUrl": CHANNEL_URLS["baidu"],
            "focus": "全国天气降温、节气年货与居家需求",
            "updatedAt": now_str,
            "keywords": collect_baidu("livelihood") or collect_baidu("realtime"),
        },
        {
            "id": "toutiao",
            "region": "domestic",
            "channel": "今日头条热榜",
            "sourceUrl": CHANNEL_URLS["toutiao"],
            "focus": "家庭实用生活与大众消费热点",
            "updatedAt": now_str,
            "keywords": collect_toutiao(),
        },
        {
            "id": "bilibili",
            "region": "domestic",
            "channel": "B站热搜",
            "sourceUrl": CHANNEL_URLS["bilibili"],
            "focus": "年轻人群桌面、文创、解压与宠物兴趣消费",
            "updatedAt": now_str,
            "keywords": collect_bilibili(),
        },
        {
            "id": "domestic_forums",
            "region": "domestic",
            "channel": "国内社区论坛（少数派 / V2EX / 豆瓣好物）",
            "sourceUrl": CHANNEL_URLS["domestic_forums"],
            "focus": "真实买家评测口碑、桌面改造与高复购日用好物讨论",
            "updatedAt": now_str,
            "keywords": (collect_sspai()[:5] + collect_douban_goodies()[:5] + collect_v2ex()[:4]),
        },
        # Overseas forums & social trends
        {
            "id": "reddit",
            "region": "global",
            "channel": "Reddit 好物与东南亚购物社区",
            "sourceUrl": CHANNEL_URLS["reddit"],
            "focus": "海外真实买家求推荐与复购口碑（耐用居家、清洁收纳、美妆、虾皮好物）",
            "updatedAt": now_str,
            "keywords": collect_reddit_communities(),
        },
        {
            "id": "x_trends",
            "region": "global",
            "channel": "X (Twitter) 东南亚与全球热搜",
            "sourceUrl": CHANNEL_URLS["x_trends"],
            "focus": "马来西亚、新加坡及全球社媒正在刷屏的节庆与流行话题",
            "updatedAt": now_str,
            "keywords": collect_x_trends(),
        },
        {
            "id": "google_trends_sea",
            "region": "global",
            "channel": "东南亚与台湾地区搜索风向",
            "sourceUrl": CHANNEL_URLS["google_trends_sea"],
            "focus": "台湾、马来西亚、新加坡当地民众实时搜索的应季商品与节庆词",
            "updatedAt": now_str,
            "keywords": collect_google_trends_sea(),
        },
        {
            "id": "product_hunt",
            "region": "global",
            "channel": "海外新品灵感社区（Product Hunt）",
            "sourceUrl": CHANNEL_URLS["product_hunt"],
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

    scripts_dir = Path(__file__).resolve().parent
    out_file = scripts_dir / "raw_signals.json"
    compact_file = scripts_dir / "signals_compact.txt"
    out_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    compact = build_compact_digest(payload)
    compact_file.write_text(compact, encoding="utf-8")

    print(f"Collected {len(active_channels)} live domestic + global channels -> {out_file}")
    print(f"Compact e-commerce digest ({len(compact.encode('utf-8'))} bytes) -> {compact_file}")
    print(f"Live CNY FX rates: {fx_rates}")
    for c in active_channels:
        print(f"  - [{c['region']}] {c['channel']}: {len(c['keywords'])} 条")


if __name__ == "__main__":
    main()
