#!/usr/bin/env python3
"""
Collect live, zero-login high-buying-intent signals from domestic Chinese platforms AND
overseas shopping communities, paired with a zero-token seasonal/festival lead-time calendar
and real-time CNY exchange rates for Shopee multi-market pricing accuracy.

Outputs:
  - scripts/raw_signals.json     (full raw snapshot with source URLs, active_peaks & 1688 offer counts)
  - scripts/signals_compact.txt  (<= 1.8 KB filtered e-commerce digest for low-token Delta LLM calls)
"""

from __future__ import annotations

import html
import json
import random
import re
import ssl
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

CN_TZ = timezone(timedelta(hours=8))
BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}
SSL_CTX = ssl.create_default_context()

MAX_COMPACT_BYTES = 1800

# ---------------- Noise Stripping & Buying-Intent Filters ----------------

TAOBAO_NOISE_RE = re.compile(
    r"(旗舰店|专营店|大全|小店|连衣裙|羽绒服|外套|牛仔裤|高跟鞋|大码|专卖店|官方店|排行榜|批发网|加盟|图片|纸祭|葬殡|殡葬|骨灰|祭祀|纸扎|燕窝)"
)

BAIDU_SUGGEST_NOISE_RE = re.compile(
    r"(养号|昵称|头像|变现|起号|文案|招商|加盟|教程|壁纸|图片大全|贴年画图片|图片|网页版|下载|登录|官网|百科|股票|作文|小说|怎么注册|朋友圈|是什么意思|大全有哪些|有哪些|什么时候贴|什么时候用|怎么办|为什么)"
)

ALI1688_THROTTLE_RE = re.compile(
    r"(punish|_____tmd_____|x5secdata|captchacdn|rgv587_flag)",
    re.IGNORECASE,
)

# Keywords indicating consumer, home, kitchen, gift, festive, apparel-accessory, beauty, pet, or organizer intent
CONSUMER_ALLOW_RE = re.compile(
    r"(厨房|收纳|保鲜|沥水|锅盖|削皮|开罐|炸锅|烘焙|餐具|杯|奶茶|饭盒|保温|清洁|除油|除垢|水垢|刷|海绵|抹布|湿巾|"
    r"保暖|挡风|护膝|毛绒|羊羔绒|手套|围巾|袜|披风|发夹|抓夹|发饰|卷发|发圈|化妆|粉扑|美妆|护肤|包|挂件|钥匙扣|礼盒|礼物|"
    r"年货|羊年|春节|新年|元旦|跨年|冬至|饺子|春联|窗花|红包|日历|台历|桌面|文具|笔袋|抱枕|毯|宅家|好物|小物|宠物|猫|狗|"
    r"斋月|开斋|防潮|除湿|防晒|降温|宋干|泼水|分装|旅行|宿舍|抽屉|缝隙|窄缝|折叠|免打孔|开箱|布置|装饰|"
    r"\b(?:kitchen|storage|organiz\w*|clean\w*|stain\w*|drain\w*|fridge|pantry|drawer|opener|peeler|silicone|air.?fryer|"
    r"rack|hook|no.?drill|rental|gift|winter|christmas|holiday|cny|lunar|new.?year|ramadan|raya|songkran|"
    r"goat|bag|pouch|leather|makeup|puff|skincare|beauty|hair|clip|shopee|desk|cozy|pet|cat|dog|lamp|"
    r"mildew|mold|humid\w*|sunscreen|brush|sponge|travel|compact|holder|mat)\b)",
    re.IGNORECASE,
)

# Noise terms (politics, sports, crime, gossip, pure stock/macro/AI-coding chatter)
NOISE_BLOCK_RE = re.compile(
    r"(去世|被查|被判|无期|贪|省委|党中央|总统|总理|辞职|特朗普|以色列|伊朗|海峡|油轮|金融\s*危機|房价|股票|ETF|定投|纳指|"
    r"阿森纳|曼联|勇士|雄鹿|篮协|夺冠|击败|逆转|点球|哈兰德|石宇奇|吴宜泽|周跃龙|BLG|离队|复联|扮演者|领奖|偷感|认亲|被拐|尸液|赔偿|黄子佼|"
    r"清退|网约车|谣言|撞车|深蹲|住院|交通事故|逆行|暴跌|臭车|野生豹子|Anthropic|DeepSeek|Supabase|CLI|MCP|SEO|Raycast|"
    r"UMNO|deposit insurance|micron|football|soccer|macarthur|mariners|election|parliament|鸡绒|2084年|贵阳和科技|科技一起过节|保暖外套|保暖裤|"
    r"明星|离婚|出轨|演唱会|门票|高考|考研|NBA|CBA|欧冠|地震|台风|疫情|谋杀|诈骗|逮捕|宣判)",
    re.IGNORECASE,
)

REDDIT_ALLOW_RE = re.compile(
    r"\b(?:recommend\w*|worth it|life changer|game changer|best|must have|organiz\w*|storage|kitchen|drawer|"
    r"clean\w*|humid\w*|mold|mildew|sunscreen|hair|shopee|haul|under \$|compact|travel|dupe|rack|brush|holder|mat|pouch|bag|no.?drill)\b",
    re.IGNORECASE,
)

REDDIT_COMPLAINT_BLOCK_RE = re.compile(
    r"(refund|scam|tracking|delayed|lost parcel|raffle|damaged|authenticity|shipping|banned|"
    r"delivery|customs|account|customer service|cancelled|how do i clean this\??$|asking about budget|"
    r"lazada|robot|floor is making|remodel|taj mahal|leaded glass|is this normal with shopee)",
    re.IGNORECASE,
)

CHANNEL_URLS = {
    "taobao": "https://www.taobao.com/",
    "ali1688_suggest": "https://www.1688.com/",
    "baidu_suggest": "https://www.baidu.com/",
    "google_shopping_suggest": "https://shopee.tw/",
    "reddit": "https://www.reddit.com/r/BuyItForLife/",
    "douyin": "https://www.douyin.com/hot",
    "baidu": "https://top.baidu.com/board?tab=livelihood",
    "toutiao": "https://www.toutiao.com/",
    "x_trends": "https://trends24.in/malaysia/",
    "google_trends_sea": "https://trends.google.com/trending?geo=TW",
}

# ---------------- Zero-Token Seasonal & Festival Lead-Time Calendar ----------------

SOLAR_PEAKS: list[dict[str, Any]] = [
    {
        "name": "元旦/跨年",
        "monthDay": (1, 1),
        "markets": ["CN", "TW"],
        "window": (5, 35),
        "cnSeeds": ["跨年 装饰", "元旦 礼盒"],
        "seaSeeds": ["new year gift"],
    },
    {
        "name": "春季收纳与开学",
        "monthDay": (2, 20),
        "markets": ["CN", "TW"],
        "window": (15, 45),
        "cnSeeds": ["换季 收纳", "开学 桌面"],
        "seaSeeds": ["spring organizer"],
    },
    {
        "name": "泰国宋干节 Songkran",
        "monthDay": (4, 13),
        "markets": ["TH"],
        "window": (25, 60),
        "cnSeeds": ["泼水节 防水袋", "户外 防晒"],
        "seaSeeds": ["songkran waterproof bag"],
    },
    {
        "name": "夏季防晒降温",
        "monthDay": (5, 1),
        "markets": ["CN", "TW", "SEA"],
        "window": (20, 55),
        "cnSeeds": ["防晒 袖套", "冰丝 降温"],
        "seaSeeds": ["cooling towel"],
    },
    {
        "name": "梅雨防潮除湿",
        "monthDay": (5, 20),
        "markets": ["CN", "TW", "SEA"],
        "window": (15, 45),
        "cnSeeds": ["防潮 除湿", "防霉 收纳"],
        "seaSeeds": ["moisture absorber"],
    },
    {
        "name": "返校季",
        "monthDay": (8, 25),
        "markets": ["CN", "TW", "MY"],
        "window": (15, 45),
        "cnSeeds": ["开学 笔袋", "宿舍 收纳"],
        "seaSeeds": ["school organizer"],
    },
    {
        "name": "双11与暖冬",
        "monthDay": (11, 1),
        "markets": ["CN", "TW"],
        "window": (15, 45),
        "cnSeeds": ["暖冬 护膝", "加厚 保暖"],
        "seaSeeds": ["winter cozy"],
    },
    {
        "name": "圣诞与跨年",
        "monthDay": (12, 25),
        "markets": ["TW", "SG", "MY", "PH"],
        "window": (10, 40),
        "cnSeeds": ["圣诞 礼盒", "跨年 装饰"],
        "seaSeeds": ["christmas gift"],
    },
]

DATED_PEAKS: list[dict[str, Any]] = [
    {
        "name": "羊年春节",
        "dates": {"2027-02-06": "羊年春节", "2028-01-26": "猴年春节"},
        "markets": ["CN", "TW", "MY", "SG"],
        "window": (12, 55),
        "cnSeeds": ["新年 窗花", "红包 挂件"],
        "seaSeeds": ["cny decor", "過年 收納"],
    },
    {
        "name": "斋月 Ramadan",
        "dates": {"2027-02-08": "斋月 Ramadan", "2028-01-28": "斋月 Ramadan"},
        "markets": ["MY", "SG", "ID"],
        "window": (20, 65),
        "cnSeeds": ["餐桌 装饰", "礼盒 分装"],
        "seaSeeds": ["ramadan decor", "ramadan organizer"],
    },
    {
        "name": "元宵节",
        "dates": {"2027-02-20": "元宵节", "2028-02-09": "元宵节"},
        "markets": ["CN", "TW"],
        "window": (10, 35),
        "cnSeeds": ["灯笼 挂饰", "元宵 装饰"],
        "seaSeeds": ["lantern decor"],
    },
    {
        "name": "开斋节 Hari Raya",
        "dates": {"2027-03-10": "开斋节 Hari Raya", "2028-02-27": "开斋节 Hari Raya"},
        "markets": ["MY", "SG"],
        "window": (20, 60),
        "cnSeeds": ["节庆 礼袋", "桌面 布置"],
        "seaSeeds": ["hari raya", "raya decor"],
    },
    {
        "name": "中秋节",
        "dates": {"2027-09-15": "中秋节", "2028-10-03": "中秋节"},
        "markets": ["CN", "TW", "MY", "SG"],
        "window": (20, 50),
        "cnSeeds": ["中秋 礼盒", "提灯 挂饰"],
        "seaSeeds": ["mid autumn gift"],
    },
]


def _classify_peak_phase(days_until: int, win_min: int, win_max: int) -> str:
    if days_until <= 11:
        return "尾声清仓期"
    if days_until < win_min:
        return "冲刺收尾期"
    if days_until <= min(52, win_max):
        return "提前备货期"
    return "早鸟预热期"


def get_active_season_peaks(today: date | datetime | None = None) -> list[dict[str, Any]]:
    """Return active seasonal & festival peaks within lead-time or fading window for any date."""
    if today is None:
        ref = datetime.now(CN_TZ).date()
    elif isinstance(today, datetime):
        ref = today.date()
    else:
        ref = today

    peaks: list[dict[str, Any]] = []

    for spec in SOLAR_PEAKS:
        m, d = spec["monthDay"]
        win_min, win_max = spec["window"]
        candidates = [date(ref.year, m, d), date(ref.year + 1, m, d)]
        future = [dt for dt in candidates if dt >= ref]
        if not future:
            continue
        target = min(future)
        days_until = (target - ref).days
        if 0 <= days_until <= win_max:
            peaks.append({
                "name": spec["name"],
                "targetDate": target.isoformat(),
                "daysUntil": days_until,
                "markets": list(spec["markets"]),
                "phase": _classify_peak_phase(days_until, win_min, win_max),
                "windowMin": win_min,
                "windowMax": win_max,
                "cnSeeds": list(spec["cnSeeds"]),
                "seaSeeds": list(spec["seaSeeds"]),
            })

    for spec in DATED_PEAKS:
        win_min, win_max = spec["window"]
        best: tuple[int, date, str] | None = None
        for iso, label in spec["dates"].items():
            dt = date.fromisoformat(iso)
            days_until = (dt - ref).days
            if 0 <= days_until <= win_max:
                if best is None or days_until < best[0]:
                    best = (days_until, dt, label)
        if best is not None:
            days_until, target, label = best
            peaks.append({
                "name": label,
                "targetDate": target.isoformat(),
                "daysUntil": days_until,
                "markets": list(spec["markets"]),
                "phase": _classify_peak_phase(days_until, win_min, win_max),
                "windowMin": win_min,
                "windowMax": win_max,
                "cnSeeds": list(spec["cnSeeds"]),
                "seaSeeds": list(spec["seaSeeds"]),
            })

    phase_order = {"提前备货期": 0, "早鸟预热期": 1, "冲刺收尾期": 2, "尾声清仓期": 3}
    peaks.sort(key=lambda p: (phase_order.get(p["phase"], 9), p["daysUntil"]))
    return peaks


def _dynamic_cn_seeds(active_peaks: list[dict[str, Any]], limit: int = 4) -> list[str]:
    seeds: list[str] = []
    # Only inject seeds for stocking/early-bird peaks (skip fading <= 11d peaks)
    for peak in active_peaks:
        if peak["daysUntil"] <= 11:
            continue
        for s in peak.get("cnSeeds", []):
            if s not in seeds:
                seeds.append(s)
            if len(seeds) >= limit:
                return seeds
    for fallback in ["清洁 缝隙", "抽屉 分隔", "开罐 削皮", "干发帽 浴帽"]:
        if len(seeds) >= limit:
            break
        if fallback not in seeds:
            seeds.append(fallback)
    return seeds[:limit]


# ---------------- HTTP Helpers ----------------

def fetch_text(url: str, timeout: int = 10, referer: str | None = None) -> str | None:
    headers = dict(BROWSER_HEADERS)
    if referer:
        headers["Referer"] = referer
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=timeout, context=SSL_CTX) as resp:
            return resp.read().decode("utf-8", errors="ignore")
    except Exception as exc:
        print(f"[warn] fetch failed ({url}): {exc}", file=sys.stderr)
        return None


def fetch_json(url: str, timeout: int = 10, referer: str | None = None) -> dict | list | None:
    raw = fetch_text(url, timeout=timeout, referer=referer)
    if not raw:
        return None
    try:
        return json.loads(raw)
    except Exception:
        return None


# ---------------- High-Buying-Intent Domestic Sources ----------------

def collect_taobao_suggestions(active_peaks: list[dict[str, Any]]) -> list[str]:
    evergreen_seeds = [
        "厨房 缝隙",
        "收纳 折叠",
        "宿舍 收纳",
        "桌面 置物",
        "防潮 除湿",
        "旅行 分装",
        "发夹 抓夹",
        "宠物 梳毛",
    ]
    seeds = evergreen_seeds + _dynamic_cn_seeds(active_peaks, limit=4)
    per_seed: list[list[str]] = []
    seen_low: set[str] = set()
    for seed in seeds:
        url = "https://suggest.taobao.com/sug?code=utf-8&q=" + urllib.parse.quote(seed)
        data = fetch_json(url, timeout=6, referer="https://www.taobao.com/")
        bucket: list[str] = []
        if isinstance(data, dict):
            for entry in data.get("result", []):
                if isinstance(entry, list) and entry:
                    kw = str(entry[0]).strip()
                    if not kw or TAOBAO_NOISE_RE.search(kw) or NOISE_BLOCK_RE.search(kw):
                        continue
                    norm = kw.lower()
                    if norm not in seen_low:
                        seen_low.add(norm)
                        bucket.append(kw)
                    if len(bucket) >= 3:
                        break
        if bucket:
            per_seed.append(bucket)
    # Round-robin across seeds so evergreen + seasonal + pet/clip all surface near the top
    out: list[str] = []
    for slot in range(3):
        for bucket in per_seed:
            if slot < len(bucket):
                out.append(bucket[slot])
    return out[:32]


def _format_offer_count(count: int) -> str:
    if count >= 10000:
        return f"{count / 10000:.1f}w"
    if count >= 1000:
        return f"{count / 1000:.1f}k"
    return str(count)


def collect_1688_suggestions(active_peaks: list[dict[str, Any]]) -> tuple[list[str], dict[str, int]]:
    """
    Rate-limit safe 1688 offer suggest (max 5 queries, 1.3-1.9s jitter, circuit-break on throttle).
    Returns (formatted_terms, offer_count_map).
    """
    base_seeds = ["厨房收纳", "折叠收纳筐", "发夹抓夹", "缝隙刷"]
    seasonal = [s.replace(" ", "") for s in _dynamic_cn_seeds(active_peaks, limit=1)]
    seeds = (base_seeds[:4] + seasonal)[:5]

    formatted: list[str] = []
    offer_counts: dict[str, int] = {}
    seen_low: set[str] = set()

    for idx, seed in enumerate(seeds):
        if idx > 0:
            time.sleep(random.uniform(1.3, 1.9))
        url = "https://suggest.1688.com/bin/suggest?type=offer&encode=utf8&q=" + urllib.parse.quote(seed)
        raw = fetch_text(url, timeout=8, referer="https://www.1688.com/")
        if not raw:
            print("[warn] 1688 suggest empty/network failure — circuit breaking.", file=sys.stderr)
            break
        stripped = raw.strip()
        if stripped in ("{}", "[]", "") or ALI1688_THROTTLE_RE.search(stripped):
            print("[warn] 1688 suggest throttled/empty {} — circuit breaking immediately.", file=sys.stderr)
            break
        # 1688 returns JS assignment: `var _suggest_result_ ={"result":[...]}`
        json_text = re.sub(r"^\s*var\s+_suggest_result_\s*=\s*", "", stripped)
        json_text = re.sub(r";\s*$", "", json_text).strip()
        try:
            data = json.loads(json_text)
        except Exception:
            print("[warn] 1688 suggest non-JSON response — circuit breaking.", file=sys.stderr)
            break
        results = data.get("result") if isinstance(data, dict) else None
        if not isinstance(results, list) or not results:
            if idx == 0:
                print("[warn] 1688 suggest empty result on first query — circuit breaking.", file=sys.stderr)
                break
            continue

        added = 0
        for entry in results:
            term = ""
            count_int: int | None = None
            if isinstance(entry, list) and entry:
                raw_t = re.sub(r"<[^>]+>", "", str(entry[0]))
                term = re.sub(r"\s+", " ", raw_t.replace("_", "").replace("%", "")).strip()
                if len(entry) >= 2:
                    m = re.search(r"\d+", str(entry[1]).replace(",", ""))
                    if m:
                        count_int = int(m.group(0))
            elif isinstance(entry, dict):
                raw_t = re.sub(r"<[^>]+>", "", str(entry.get("q") or entry.get("name") or ""))
                term = re.sub(r"\s+", " ", raw_t.replace("_", "").replace("%", "")).strip()
                raw_c = entry.get("count") or entry.get("num")
                if raw_c is not None:
                    m = re.search(r"\d+", str(raw_c).replace(",", ""))
                    if m:
                        count_int = int(m.group(0))

            if not term or TAOBAO_NOISE_RE.search(term) or NOISE_BLOCK_RE.search(term):
                continue
            norm = term.lower()
            if norm in seen_low:
                continue
            seen_low.add(norm)
            if count_int is not None and count_int > 0:
                offer_counts[term] = count_int
                formatted.append(f"{term}({_format_offer_count(count_int)})")
            else:
                formatted.append(term)
            added += 1
            if added >= 3:
                break

    return formatted[:15], offer_counts


def collect_baidu_shopping_suggest(active_peaks: list[dict[str, Any]]) -> list[str]:
    seeds = ["厨房 实用 小工具", "平价 收纳 好物", "宿舍 必备 小物"]
    seasonal = _dynamic_cn_seeds(active_peaks, limit=1)
    seeds.extend(seasonal)
    out: list[str] = []
    seen_low: set[str] = set()
    for seed in seeds[:4]:
        url = "https://www.baidu.com/sugrec?prod=pc&wd=" + urllib.parse.quote(seed)
        data = fetch_json(url, timeout=7, referer="https://www.baidu.com/")
        if not isinstance(data, dict):
            continue
        added = 0
        for entry in data.get("g") or []:
            if not isinstance(entry, dict):
                continue
            kw = str(entry.get("q") or "").strip()
            if not kw or BAIDU_SUGGEST_NOISE_RE.search(kw) or NOISE_BLOCK_RE.search(kw):
                continue
            norm = kw.lower()
            if norm not in seen_low:
                seen_low.add(norm)
                out.append(kw)
                added += 1
            if added >= 3:
                break
    return out[:14]


# ---------------- High-Buying-Intent Overseas Sources ----------------

def collect_google_shopping_suggest(active_peaks: list[dict[str, Any]]) -> list[str]:
    peak_names = " ".join(p["name"] for p in active_peaks if p["daysUntil"] > 11)
    tw_second = "過年 收納" if ("春节" in peak_names or "新年" in peak_names) else "蝦皮 好物"
    my_queries = ["shopee kitchen"]
    if "斋月" in peak_names or "Ramadan" in peak_names:
        my_queries.append("ramadan decor")
    elif "开斋" in peak_names or "Raya" in peak_names:
        my_queries.append("hari raya")
    elif "春节" in peak_names:
        my_queries.append("cny decor")

    jobs = [
        ("TW", "zh-TW", "蝦皮 收納"),
        ("TW", "zh-TW", tw_second),
        *[("MY", "en", q) for q in my_queries[:2]],
        ("PH", "en", "shopee organizer"),
    ]
    per_job: list[list[str]] = []
    seen_low: set[str] = set()
    for gl, hl, seed in jobs:
        url = (
            "https://suggestqueries.google.com/complete/search?"
            f"client=firefox&hl={hl}&gl={gl}&q={urllib.parse.quote(seed)}"
        )
        data = fetch_json(url, timeout=8)
        if not isinstance(data, list) or len(data) < 2 or not isinstance(data[1], list):
            continue
        bucket: list[str] = []
        for raw in data[1]:
            kw = str(raw).strip()
            if not kw or NOISE_BLOCK_RE.search(kw) or BAIDU_SUGGEST_NOISE_RE.search(kw):
                continue
            if re.search(r"\b(login|seller|download|app|apk|careers|customer service|tracking)\b", kw, re.I):
                continue
            tagged = f"[{gl}] {kw}"
            norm = tagged.lower()
            if norm not in seen_low:
                seen_low.add(norm)
                bucket.append(tagged)
            if len(bucket) >= 3:
                break
        if bucket:
            per_job.append(bucket)
    # Round-robin across TW/MY/PH jobs so every region & Ramadan/CNY query surfaces
    out: list[str] = []
    for slot in range(3):
        for bucket in per_job:
            if slot < len(bucket):
                out.append(bucket[slot])
    return out[:18]


def _fetch_reddit_sub(sub: str) -> dict | None:
    url = f"https://arctic-shift.photon-reddit.com/api/posts/search?subreddit={sub}&limit=10&sort=desc"
    for attempt in range(2):
        try:
            req = urllib.request.Request(url, headers=BROWSER_HEADERS)
            with urllib.request.urlopen(req, timeout=10, context=SSL_CTX) as resp:
                return json.loads(resp.read().decode("utf-8", errors="ignore"))
        except urllib.error.HTTPError as exc:
            if exc.code in (422, 429, 500, 502, 503, 504) and attempt == 0:
                time.sleep(1.5)
                continue
            print(f"[warn] reddit r/{sub} HTTP {exc.code}", file=sys.stderr)
            return None
        except Exception as exc:
            if attempt == 0:
                time.sleep(1.5)
                continue
            print(f"[warn] reddit r/{sub} failed: {exc}", file=sys.stderr)
            return None
    return None


def collect_reddit_communities() -> list[str]:
    """Pull moderated, high-buying-intent product/home/SEA Reddit posts with per-sub cap of 2."""
    subs = [
        "BuyItForLife",
        "organization",
        "OrganizationPorn",
        "kitchen",
        "HomeImprovement",
        "gadgets",
        "CleaningTips",
        "malaysia",
        "singapore",
        "ShopeePH",
        "Frugal",
    ]
    out: list[str] = []
    for sub in subs:
        data = _fetch_reddit_sub(sub)
        if not isinstance(data, dict):
            continue
        kept_sub = 0
        for post in data.get("data", []):
            if post.get("over_18"):
                continue
            title = html.unescape(str(post.get("title", "")).strip())
            if not title or len(title) < 8:
                continue
            if REDDIT_COMPLAINT_BLOCK_RE.search(title) or NOISE_BLOCK_RE.search(title):
                continue
            if not REDDIT_ALLOW_RE.search(title):
                continue
            out.append(f"[r/{sub}] {title[:90]}")
            kept_sub += 1
            if kept_sub >= 2:
                break
    return out[:22]


# ---------------- Demoted Light Seasonal/Consumer Hints ----------------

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


def collect_x_trends() -> list[str]:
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
    """Collect Google Trends daily RSS across Taiwan, Malaysia, Singapore, Philippines & Thailand."""
    out: list[str] = []
    for label, geo in [("台湾", "TW"), ("马来", "MY"), ("新加坡", "SG"), ("菲律宾", "PH"), ("泰国", "TH")]:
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
                    if count >= 6:
                        break
        except Exception:
            continue
    return out[:30]


def collect_exchange_rates() -> dict[str, float]:
    """Fetch live CNY -> TWD / MYR / SGD / PHP / THB exchange rates with safe fallback."""
    fallback = {"TW": 4.46, "MY": 0.61, "SG": 0.186, "PH": 8.05, "TH": 4.76}
    data = fetch_json("https://open.er-api.com/v6/latest/CNY", timeout=9)
    if not isinstance(data, dict) or data.get("result") != "success":
        return fallback
    rates = data.get("rates", {})
    mapping = {"TW": "TWD", "MY": "MYR", "SG": "SGD", "PH": "PHP", "TH": "THB"}
    out: dict[str, float] = {}
    for code, curr in mapping.items():
        val = rates.get(curr)
        out[code] = round(float(val), 4) if val else fallback[code]
    return out


# ---------------- Compact E-commerce Signal Compressor ----------------

_SUB_SHORT_MAP = {
    "[r/BuyItForLife]": "[BIFL]",
    "[r/organization]": "[org]",
    "[r/OrganizationPorn]": "[orgP]",
    "[r/kitchen]": "[kit]",
    "[r/HomeImprovement]": "[home]",
    "[r/gadgets]": "[gdg]",
    "[r/CleaningTips]": "[clean]",
    "[r/malaysia]": "[MY]",
    "[r/singapore]": "[SG]",
    "[r/ShopeePH]": "[SP]",
    "[r/Frugal]": "[frg]",
}


def _clean_kw(text: str, max_chars: int = 48) -> str:
    t = re.sub(r"\s+", " ", text).replace("—", " ").replace("——", " ").strip()
    for long_tag, short_tag in _SUB_SHORT_MAP.items():
        t = t.replace(long_tag, short_tag)
    if len(t) > max_chars:
        t = t[: max_chars - 1].rstrip() + "…"
    return t


def _filter_ecommerce_keywords(channel_id: str, keywords: list[str], limit: int) -> list[str]:
    kept: list[str] = []
    seen_lower: set[str] = set()
    generic_skip = {"好物", "收纳柜", "厨房神器大全", "保暖衣", "收纳"}
    for raw in keywords:
        kw = _clean_kw(raw)
        if not kw or kw in generic_skip or NOISE_BLOCK_RE.search(kw):
            continue
        if channel_id == "taobao":
            if TAOBAO_NOISE_RE.search(kw):
                continue
        elif channel_id in {"ali1688_suggest", "baidu_suggest", "google_shopping_suggest"}:
            if BAIDU_SUGGEST_NOISE_RE.search(kw):
                continue
        elif channel_id == "reddit":
            if REDDIT_COMPLAINT_BLOCK_RE.search(kw) or not REDDIT_ALLOW_RE.search(kw):
                continue
        else:
            if not CONSUMER_ALLOW_RE.search(kw):
                continue
        norm = kw.lower()
        if norm in seen_lower:
            continue
        seen_lower.add(norm)
        kept.append(kw)
        if len(kept) >= limit:
            break
    return kept


def _format_peaks_line(active_peaks: list[dict[str, Any]]) -> str:
    if not active_peaks:
        return "PEAKS: 常青日常窗口"
    parts = []
    for p in active_peaks[:4]:
        mk = "/".join(p.get("markets", []))
        parts.append(f"{p['name']}({p['daysUntil']}d·{mk}·{p['phase']})")
    return "PEAKS: " + "; ".join(parts)


def build_compact_digest(payload: dict[str, Any]) -> str:
    """Create a denoised <= 1.8 KB UTF-8 digest with real source URLs for Delta LLM enrichment."""
    fx = payload.get("exchangeRates", {})
    fx_line = f"FX(1CNY): TW={fx.get('TW')} MY={fx.get('MY')} SG={fx.get('SG')} PH={fx.get('PH')} TH={fx.get('TH')}"
    peaks_line = _format_peaks_line(payload.get("active_peaks") or [])

    lines = [
        f"DATE: {payload.get('collectedAt', '')} (Asia/Shanghai)",
        fx_line,
        peaks_line,
    ]

    ch_map = {ch.get("id", ""): ch for ch in payload.get("channels", [])}

    high_intent_specs = [
        ("taobao", "CN", "淘宝", 10),
        ("ali1688_suggest", "CN", "1688", 8),
        ("baidu_suggest", "CN", "百度意图", 6),
        ("google_shopping_suggest", "GL", "Shopee搜索", 8),
        ("reddit", "GL", "Reddit", 8),
    ]
    for cid, region, tag, lim in high_intent_specs:
        ch = ch_map.get(cid)
        if not ch:
            continue
        filtered = _filter_ecommerce_keywords(cid, ch.get("keywords", []), lim)
        if not filtered:
            continue
        url = ch.get("sourceUrl") or CHANNEL_URLS.get(cid, "")
        lines.append(f"[{region}|{tag}] {'; '.join(filtered)} | {url}")

    # Demoted light allowlist-only hints: 0-2 items max combined from douyin/baidu/toutiao/x_trends
    # plus 0-2 items max from google_trends_sea (combined under [GL|热点]).
    hot_hints: list[str] = []
    for cid in ("douyin", "baidu", "toutiao", "x_trends"):
        ch = ch_map.get(cid)
        if not ch:
            continue
        for kw in _filter_ecommerce_keywords(cid, ch.get("keywords", []), 2):
            if kw not in hot_hints:
                hot_hints.append(kw)
            if len(hot_hints) >= 2:
                break
        if len(hot_hints) >= 2:
            break

    gt_hints: list[str] = []
    gt_ch = ch_map.get("google_trends_sea")
    if gt_ch:
        gt_hints = _filter_ecommerce_keywords("google_trends_sea", gt_ch.get("keywords", []), 2)

    combined_hints = hot_hints + [h for h in gt_hints if h not in hot_hints]
    if combined_hints:
        lines.append(f"[GL|热点] {'; '.join(combined_hints[:3])} | {CHANNEL_URLS['google_trends_sea']}")

    compact = "\n".join(lines).strip()
    while len(compact.encode("utf-8")) > MAX_COMPACT_BYTES and len(lines) > 3:
        longest_idx = max(range(3, len(lines)), key=lambda i: len(lines[i].encode("utf-8")))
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

    now_dt = datetime.now(CN_TZ)
    now_str = now_dt.strftime("%Y-%m-%d %H:%M")
    active_peaks = get_active_season_peaks(now_dt.date())

    ali_terms, ali_offer_counts = collect_1688_suggestions(active_peaks)

    channels: list[dict[str, Any]] = [
        # High-buying-intent domestic sources
        {
            "id": "taobao",
            "region": "domestic",
            "tier": "high_intent",
            "channel": "淘宝买家热搜（痛点+应季）",
            "sourceUrl": CHANNEL_URLS["taobao"],
            "focus": "12组常青痛点与应季词的真实消费者搜索下拉词",
            "updatedAt": now_str,
            "keywords": collect_taobao_suggestions(active_peaks),
        },
        {
            "id": "ali1688_suggest",
            "region": "domestic",
            "tier": "high_intent",
            "channel": "1688 供给下拉词与货源数",
            "sourceUrl": CHANNEL_URLS["ali1688_suggest"],
            "focus": "实时供给量甜点探测（限频<=5次，带offer数）",
            "updatedAt": now_str,
            "keywords": ali_terms,
            "offerCounts": ali_offer_counts,
        },
        {
            "id": "baidu_suggest",
            "region": "domestic",
            "tier": "high_intent",
            "channel": "百度购物意图下拉词",
            "sourceUrl": CHANNEL_URLS["baidu_suggest"],
            "focus": "UTF-8 购买意图长尾需求（已过滤养号/教程噪音）",
            "updatedAt": now_str,
            "keywords": collect_baidu_shopping_suggest(active_peaks),
        },
        # High-buying-intent overseas sources
        {
            "id": "google_shopping_suggest",
            "region": "global",
            "tier": "high_intent",
            "channel": "Google 台湾/马来/菲律宾 Shopee 搜索建议",
            "sourceUrl": CHANNEL_URLS["google_shopping_suggest"],
            "focus": "当地买家真实的虾皮品类与节庆搜索词",
            "updatedAt": now_str,
            "keywords": collect_google_shopping_suggest(active_peaks),
        },
        {
            "id": "reddit",
            "region": "global",
            "tier": "high_intent",
            "channel": "Reddit 高意图选品与东南亚社区",
            "sourceUrl": CHANNEL_URLS["reddit"],
            "focus": "11个垂直版块求推荐/耐用/清洁/虾皮好物讨论（每版块<=2条）",
            "updatedAt": now_str,
            "keywords": collect_reddit_communities(),
        },
        # Demoted light seasonal/consumer hints (strict allowlist only)
        {
            "id": "google_trends_sea",
            "region": "global",
            "tier": "hint",
            "channel": "Google Trends 新马台菲泰热搜（生活过滤）",
            "sourceUrl": CHANNEL_URLS["google_trends_sea"],
            "focus": "仅作应季消费关键词补充提示",
            "updatedAt": now_str,
            "keywords": collect_google_trends_sea(),
        },
        {
            "id": "douyin",
            "region": "domestic",
            "tier": "hint",
            "channel": "抖音热榜（仅消费白名单）",
            "sourceUrl": CHANNEL_URLS["douyin"],
            "focus": "轻度节令与生活热点提示",
            "updatedAt": now_str,
            "keywords": collect_douyin(),
        },
        {
            "id": "baidu",
            "region": "domestic",
            "tier": "hint",
            "channel": "百度民生热搜（仅消费白名单）",
            "sourceUrl": CHANNEL_URLS["baidu"],
            "focus": "轻度节气降温与居家提示",
            "updatedAt": now_str,
            "keywords": collect_baidu("livelihood") or collect_baidu("realtime"),
        },
        {
            "id": "toutiao",
            "region": "domestic",
            "tier": "hint",
            "channel": "今日头条热榜（仅消费白名单）",
            "sourceUrl": CHANNEL_URLS["toutiao"],
            "focus": "轻度家庭实用生活提示",
            "updatedAt": now_str,
            "keywords": collect_toutiao(),
        },
        {
            "id": "x_trends",
            "region": "global",
            "tier": "hint",
            "channel": "X 东南亚趋势（仅消费白名单）",
            "sourceUrl": CHANNEL_URLS["x_trends"],
            "focus": "轻度节庆氛围提示",
            "updatedAt": now_str,
            "keywords": collect_x_trends(),
        },
    ]

    active_channels = [c for c in channels if c["keywords"]]
    fx_rates = collect_exchange_rates()

    payload = {
        "collectedAt": now_str,
        "exchangeRates": fx_rates,
        "active_peaks": active_peaks,
        "totalChannels": len(active_channels),
        "channels": active_channels,
    }

    scripts_dir = Path(__file__).resolve().parent
    out_file = scripts_dir / "raw_signals.json"
    compact_file = scripts_dir / "signals_compact.txt"
    out_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    compact = build_compact_digest(payload)
    compact_file.write_text(compact, encoding="utf-8")

    print(f"Collected {len(active_channels)} live channels ({len(active_peaks)} active seasonal peaks) -> {out_file}")
    print(f"Compact e-commerce digest ({len(compact.encode('utf-8'))} bytes) -> {compact_file}")
    print(f"Live CNY FX rates: {fx_rates}")
    for p in active_peaks:
        print(f"  * [PEAK] {p['name']} ({p['daysUntil']}d, {'/'.join(p['markets'])}, {p['phase']})")
    for c in active_channels:
        print(f"  - [{c['region']}|{c.get('tier', 'hint')}] {c['channel']}: {len(c['keywords'])} 条")


if __name__ == "__main__":
    main()
