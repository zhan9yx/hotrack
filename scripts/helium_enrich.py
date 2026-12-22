#!/usr/bin/env python3
"""
High-efficiency Delta enrichment & deterministic 100-point scoring engine for 好货风向标.

Key capabilities:
  1) Zero-token 1688 supply probe cache (`scripts/.supply_cache.json`, TTL 7 days).
  2) Deterministic 5-dimension 100-point `compute_selection_score()`:
       - 需求真实度与多源共振 (25)
       - 1688 供给与竞争甜点 (20)
       - 利润倍率与价格带 (25)
       - 履约轻小与低退货风险 (15)
       - 节令提前卡位与视觉传播 (15)
  3) Deterministic plain-Chinese `hitAngle` (6-10 chars) + 3 real-data `selectionReasons`.
  4) Micro-subcategory deduplication (max 3 across 24 items, max 2 within a single category)
     and 4-level Delta replacement priority.
  5) Low-token Helium Delta merge (3-6 product replacements + 1 micro-lesson + radar + heat updates),
     preserving 8 home / 8 xiaohongshu / 8 shopee balance, archive snapshots, and zero-rebuild docs/ sync.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import time
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from collect_signals import get_active_season_peaks, write_compact_from_raw
from fetch_real_photos import probe_1688_supply

ROOT = SCRIPTS_DIR.parent
RAW_SIGNALS_PATH = SCRIPTS_DIR / "raw_signals.json"
COMPACT_SIGNALS_PATH = SCRIPTS_DIR / "signals_compact.txt"
SUPPLY_CACHE_PATH = SCRIPTS_DIR / ".supply_cache.json"
PUBLIC_DATA_DIR = ROOT / "public" / "data"
PUBLIC_IMG_DIR = ROOT / "public" / "images" / "products"
TRENDS_PATH = PUBLIC_DATA_DIR / "trends.json"
BACKUP_PATH = PUBLIC_DATA_DIR / "trends.prev.json"
ARCHIVE_DIR = PUBLIC_DATA_DIR / "archive"
ARCHIVE_INDEX_PATH = ARCHIVE_DIR / "index.json"
DOCS_DATA_DIR = ROOT / "docs" / "data"
DOCS_IMG_DIR = ROOT / "docs" / "images" / "products"

CN_TZ = timezone(timedelta(hours=8))
VALID_CATEGORIES = ("home", "xiaohongshu", "shopee")
VALID_PLATFORMS = {"xiaohongshu", "shopee", "both"}
VALID_STAGES = {"rising", "hot", "early"}
TARGET_PER_CATEGORY = 8
MAX_ARCHIVE_DAYS = 30
MAX_MICRO_LESSONS = 5
SUPPLY_CACHE_TTL_DAYS = 7
SUPPLY_FAIL_RETRY_HOURS = 6

SELECTION_METHOD = "五维100分制（需求25+供给20+利润25+履约15+节令传播15），含1688实时抽样与类目轮换"

FORBIDDEN_REPLACEMENTS = [
    ("孝敬爸妈", "居家保暖"),
    ("爸妈", "亲友或自己"),
    ("父母", "家人"),
    ("中老年", "注重保暖人群"),
    ("老人", "居家日常"),
    ("长辈", "亲友"),
    ("问孩子", "查官方指引"),
    ("老寒腿", "冬季防寒"),
    ("毛孩子", "宠物"),
    ("给孩子", "走亲访友"),
    ("孩子", "家里人"),
    ("子女", "家人"),
    ("阿姨", "朋友"),
    ("叔叔", "朋友"),
    ("捂紧钱包", "理性下单"),
    ("别慌", "不用急"),
]

COPY_BAD_TW_PATTERNS = [
    ("台灣現貨感", "海外跨境出貨"),
    ("台灣現貨", "海外跨境出貨"),
    ("本島出貨", "海外跨境出貨"),
    ("台湾现货感", "海外跨境出货"),
    ("台湾现货", "海外跨境出货"),
    ("本岛出货", "海外跨境出货"),
    ("利是封", "紅包袋"),
]

COPY_BAD_EN_REGEX = re.compile(
    r"\b(?:hi\s+dear|dear\s+valued\s+customer|sincerely\s+apologize\s+for\s+any\s+inconvenience|please\s+rest\s+assured|your\s+kind\s+patience)[,!\.\s]*",
    re.IGNORECASE,
)

CHANNEL_LINK_MAP = [
    ("淘宝", {"label": "淘宝热搜", "url": "https://www.taobao.com/"}),
    ("1688", {"label": "1688货源", "url": "https://www.1688.com/"}),
    ("义乌", {"label": "义乌购榜单", "url": "https://www.yiwugo.com/"}),
    ("百度意图", {"label": "百度搜索", "url": "https://www.baidu.com/"}),
    ("百度", {"label": "百度民生", "url": "https://top.baidu.com/board?tab=livelihood"}),
    ("抖音", {"label": "抖音热榜", "url": "https://www.douyin.com/hot"}),
    ("头条", {"label": "今日头条", "url": "https://www.toutiao.com/"}),
    ("BuyItForLife", {"label": "Reddit好物", "url": "https://www.reddit.com/r/BuyItForLife/"}),
    ("organization", {"label": "Reddit收纳", "url": "https://www.reddit.com/r/organization/"}),
    ("OrganizationPorn", {"label": "Reddit收纳", "url": "https://www.reddit.com/r/OrganizationPorn/"}),
    ("CleaningTips", {"label": "Reddit清洁", "url": "https://www.reddit.com/r/CleaningTips/"}),
    ("kitchen", {"label": "Reddit厨房", "url": "https://www.reddit.com/r/kitchen/"}),
    ("HomeImprovement", {"label": "Reddit家居", "url": "https://www.reddit.com/r/HomeImprovement/"}),
    ("gadgets", {"label": "Reddit小物", "url": "https://www.reddit.com/r/gadgets/"}),
    ("Frugal", {"label": "Reddit省钱", "url": "https://www.reddit.com/r/Frugal/"}),
    ("Shopee", {"label": "虾皮台湾", "url": "https://shopee.tw/"}),
    ("虾皮", {"label": "虾皮台湾", "url": "https://shopee.tw/"}),
    ("Reddit", {"label": "Reddit好物", "url": "https://www.reddit.com/r/BuyItForLife/"}),
    ("马来", {"label": "马来趋势", "url": "https://trends.google.com/trending?geo=MY"}),
    ("新加坡", {"label": "新加坡趋势", "url": "https://trends.google.com/trending?geo=SG"}),
    ("菲律宾", {"label": "菲律宾趋势", "url": "https://trends.google.com/trending?geo=PH"}),
    ("泰国", {"label": "泰国趋势", "url": "https://trends.google.com/trending?geo=TH"}),
    ("台湾", {"label": "台湾趋势", "url": "https://trends.google.com/trending?geo=TW"}),
]

# ---------------- Scoring & Taxonomy Constants ----------------

SENSITIVE_CARGO_RE = re.compile(
    r"(电池|充电|USB|磁铁|磁吸|磁性|带磁|强磁|液体|喷雾|膏体|粉末|精油|玻璃(?!贴|膜|窗|器贴)|陶瓷|易碎)"
)

SENSITIVE_NEGATION_RE = re.compile(
    r"(?:无|不含|零|不带|非|免|避免|没有|告别|替代|远离)[\u4e00-\u9fff]{0,2}(?:电池|充电|USB|磁铁|磁吸|磁性|液体|喷雾|膏体|粉末|精油|玻璃|陶瓷|易碎)"
)


def _is_sensitive_cargo(product: dict[str, Any]) -> bool:
    """Detect genuinely sensitive/fragile cargo without false-triggering on '无液体无电池' or '玻璃贴'."""
    raw_blob = " ".join([
        str(product.get("name") or ""),
        str(product.get("subCategory") or ""),
        " ".join(str(k) for k in (product.get("sourcingKeywords") or [])),
    ])
    cleaned = SENSITIVE_NEGATION_RE.sub("", raw_blob)
    return bool(SENSITIVE_CARGO_RE.search(cleaned))

SIZING_RISK_RE = re.compile(
    r"(?:(?<![A-Za-z])(?:S/M/L/XL|XL|XXL)(?![A-Za-z])|尺码|鞋码|连衣裙|牛仔裤|短裤|长裤|外套)"
)

BUNDLE_FRIENDLY_RE = re.compile(
    r"(?:2个|2件|2条|2只|2色装|双色装|3支|6枚|12个|20片|套装|组合|双槽|多只|两包|三件|两件|双条|1双|一对)"
)

VISUAL_PAIN_KEYWORDS = (
    "对比", "改造", "窄缝", "缝隙", "沥水", "防油", "防滑", "免打孔",
    "折叠", "透明", "立体", "烫金", "静电", "速干", "免洗", "去污",
    "省力", "防割手", "防泼水", "分层", "压缩", "挂式",
)

KEYWORD_STOP_TERMS = {
    "新款", "升级", "家用", "通用", "便携", "多功能", "两件装", "2件装", "2个装",
    "2只装", "2条装", "2色可选", "均码", "可选", "组合", "加厚", "标准", "中号",
    "大号", "小号", "创意", "原创", "网红", "同款", "小红书", "小红书同款", "套装",
    "实用", "好物", "神器", "款", "装", "耐用", "防滑", "食品级", "环保", "高颜值",
    "大容量", "高密度", "可爱", "卡通", "复古", "简约", "北欧", "奶油", "ins",
}

MICRO_BUCKET_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("宠物用品", re.compile(r"(宠物|猫咪|小型犬|猫|狗|遛狗|猫砂)")),
    ("节庆装饰", re.compile(r"(窗花|福字|红包|利是封|灯笼|春联|年货|羊年|圣诞|斋月|开斋|撕撕乐日历|台历|日历|新年挂饰|节庆装饰)")),
    ("清洁刷具", re.compile(r"(清洁刷|缝隙刷|魔力擦|清洁海绵|除垢|去污|抹布|湿巾|刮水|清洁耗材)")),
    ("旅行分装", re.compile(r"(分装瓶|分装袋|旅行分装|压缩收纳袋|洗漱分装|护照包)")),
    ("餐桌餐具", re.compile(r"(餐具|碗盘|筷勺|水杯|保温杯|饭盒|茶具|餐桌)")),
    ("桌面理线", re.compile(r"(笔袋|文具|理线|数据线|键盘|桌面文创|手机支架)")),
    ("随身包袋", re.compile(r"(化妆包|奶茶收纳包|托特|手提.*包|零钱卡包|卡包|随身包|帆布包|钱包)")),
    ("个人配饰", re.compile(r"(抓夹|发夹|发饰|发圈|鲨鱼夹|干发帽|粉扑|美妆工具|化妆海绵|梳子|耳饰|发带|胸针|钥匙扣)")),
    ("保暖防风", re.compile(r"(保暖护膝|保暖手套|围巾|防风|耳罩|暖贴|发热|冬季保暖|羊羔绒.*护膝)")),
    ("厨房工具", re.compile(r"(削皮|开罐|烤盘|硅胶碗|空气炸锅|压模|饺子|锅盖.*垫|锅铲垫|厨房小工具|厨房神器|烘焙)")),
    ("空间收纳", re.compile(r"(收纳筐|收纳盒|收纳架|置物架|分隔|壁挂|抽屉|沥水篮|挂钩|储物篮|冰箱.*盒|整理盒|收纳格)")),
]

SEASON_MATCH_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("羊年春节", re.compile(r"(羊年|春节|新年|福字|窗花|红包|利是封|春联|年货|撕撕乐日历)")),
    ("猴年春节", re.compile(r"(猴年|春节|新年|福字|窗花|红包|利是封|春联|年货)")),
    ("斋月 Ramadan", re.compile(r"(斋月|ramadan)", re.IGNORECASE)),
    ("开斋节 Hari Raya", re.compile(r"(开斋|hari raya|raya)", re.IGNORECASE)),
    ("元宵节", re.compile(r"(元宵|花灯|提灯)")),
    ("泰国宋干节 Songkran", re.compile(r"(宋干|泼水节|songkran)", re.IGNORECASE)),
    ("夏季防晒降温", re.compile(r"(防晒|降温|冰丝|冰袖|遮阳)")),
    ("梅雨防潮除湿", re.compile(r"(梅雨|防潮|除湿|防霉)")),
    ("春季收纳与开学", re.compile(r"(换季收纳|春季开学|开学季)")),
    ("返校季", re.compile(r"(返校|宿舍开学)")),
    ("中秋节", re.compile(r"(中秋|月饼盒|玉兔)")),
    ("双11与暖冬", re.compile(r"(双11|暖冬)")),
    ("圣诞与跨年", re.compile(r"(圣诞|christmas|xmas|平安夜)", re.IGNORECASE)),
    ("元旦/跨年", re.compile(r"(元旦|跨年)")),
]

HIGH_INTENT_DOMESTIC_IDS = {"taobao", "ali1688_suggest", "baidu_suggest"}
HIGH_INTENT_GLOBAL_IDS = {"google_shopping_suggest", "reddit"}


def estimate_tokens(text: str) -> int:
    """Rough conservative token estimate for mixed Chinese/English JSON text."""
    return max(1, int(round(len(text.encode("utf-8")) / 2.6)))


def clean_str(val: str) -> str:
    s = str(val).replace("——", "，").replace("—", "，").replace(" – ", "，").strip()
    for bad, good in FORBIDDEN_REPLACEMENTS:
        if bad in s:
            s = s.replace(bad, good)
    return s


def clean_copy_str(val: str, *, is_tw: bool = False, is_en: bool = False) -> str:
    s = clean_str(val)
    if is_tw:
        for bad, good in COPY_BAD_TW_PATTERNS:
            if bad in s:
                s = s.replace(bad, good)
    if is_en:
        s = COPY_BAD_EN_REGEX.sub("", s).strip()
        if s and s[0].islower():
            s = s[0].upper() + s[1:]
    return re.sub(r"\s{2,}", " ", s).strip()


def sanitize_copy_drafts(raw_drafts: Any, pid: str = "") -> dict | None:
    if not isinstance(raw_drafts, dict):
        return None
    raw_hooks = raw_drafts.get("xhsHooks") if isinstance(raw_drafts.get("xhsHooks"), dict) else {}
    unbox = clean_copy_str(str(raw_hooks.get("unbox", "")))
    pain = clean_copy_str(str(raw_hooks.get("pain", "")))
    caveat = clean_copy_str(str(raw_hooks.get("caveat", "")))
    tw_note = clean_copy_str(str(raw_drafts.get("twNote", "")), is_tw=True)
    sea_note = clean_copy_str(str(raw_drafts.get("seaNote", "")), is_en=True)
    sea_note_zh = clean_copy_str(str(raw_drafts.get("seaNoteZh", "")))
    if not any([unbox, pain, caveat, tw_note, sea_note, sea_note_zh]):
        return None
    out = {
        "xhsHooks": {
            "unbox": unbox,
            "pain": pain,
            "caveat": caveat,
        },
        "twNote": tw_note,
        "seaNote": sea_note,
        "seaNoteZh": sea_note_zh,
    }
    missing = [
        k for k, v in (
            ("xhsHooks.unbox", unbox),
            ("xhsHooks.pain", pain),
            ("xhsHooks.caveat", caveat),
            ("twNote", tw_note),
            ("seaNote", sea_note),
            ("seaNoteZh", sea_note_zh),
        ) if not v
    ]
    if missing and pid:
        print(f"[warn] copyDrafts incomplete for {pid}: missing {', '.join(missing)}")
    return out


def _links_from_channels(channels: list[str], limit: int = 2) -> list[dict]:
    blob = " ".join(channels)
    out: list[dict] = []
    seen_urls: set[str] = set()
    for key, link in CHANNEL_LINK_MAP:
        if key in blob and link["url"] not in seen_urls:
            out.append(dict(link))
            seen_urls.add(link["url"])
            if len(out) >= limit:
                break
    if not out:
        out.append({"label": "1688货源", "url": "https://www.1688.com/"})
    return out


def validate_source_links(raw_links: Any, fallback_channels: list[str], max_links: int = 4) -> list[dict]:
    valid: list[dict] = []
    seen: set[str] = set()
    if isinstance(raw_links, list):
        for entry in raw_links:
            if not isinstance(entry, dict):
                continue
            label = clean_str(str(entry.get("label", "")))
            url = str(entry.get("url", "")).strip()
            if not label or not url.startswith("https://") or "http" in label:
                continue
            if len(label) > 12:
                label = label[:12].strip()
            if url not in seen:
                valid.append({"label": label, "url": url})
                seen.add(url)
                if len(valid) >= max_links:
                    break
    if not valid:
        valid = _links_from_channels(fallback_channels, limit=min(2, max_links))
    return valid


def validate_product(item: dict) -> dict:
    for key in ["id", "name", "subCategory", "reason", "inspectionTip", "pitfallTip"]:
        if not isinstance(item.get(key), str) or not item[key].strip():
            raise ValueError(f"Missing/empty field: {key}")
        item[key] = clean_str(item[key])

    if item.get("category") not in VALID_CATEGORIES:
        raise ValueError(f"Invalid category: {item.get('category')}")
    if item.get("platform") not in VALID_PLATFORMS:
        item["platform"] = "both"
    if item.get("trendStage") not in VALID_STAGES:
        item["trendStage"] = "hot"

    item["image"] = item.get("image") or f"./images/products/{item['id']}.jpg"
    if item.get("overseasBuzz"):
        item["overseasBuzz"] = clean_str(str(item["overseasBuzz"]))

    for num_key in ["costMin", "costMax", "suggestedPrice", "profitMin", "profitMax"]:
        item[num_key] = round(float(item[num_key]), 1)
    for int_key in ["rating", "heatScore", "marginPercent", "weightGrams"]:
        item[int_key] = int(round(float(item[int_key])))
    item["heatScore"] = max(60, min(99, item["heatScore"]))
    item["rating"] = max(1, min(5, item["rating"]))

    item["dropshipFriendly"] = bool(item.get("dropshipFriendly", True))
    item["sourceChannels"] = [clean_str(str(x)) for x in item.get("sourceChannels", [])][:3]
    item["sourceLinks"] = validate_source_links(item.get("sourceLinks"), item["sourceChannels"], max_links=2)
    item["sourcingKeywords"] = [clean_str(str(x)) for x in item.get("sourcingKeywords", [])][:3]
    if not item["sourcingKeywords"]:
        raise ValueError(f"Missing sourcingKeywords for {item['id']}")

    if item.get("coreNoun"):
        cn = clean_str(str(item["coreNoun"]))
        if len(cn) > 10:
            cn = cn[:10].strip()
        if cn:
            item["coreNoun"] = cn
    else:
        item.pop("coreNoun", None)

    if isinstance(item.get("mustRejectNouns"), list):
        rejects = [clean_str(str(x)) for x in item["mustRejectNouns"] if str(x).strip()][:3]
        if rejects:
            item["mustRejectNouns"] = rejects
        else:
            item.pop("mustRejectNouns", None)
    else:
        item.pop("mustRejectNouns", None)

    xhs = item.get("xhsTemplate") or {}
    item["xhsTemplate"] = {
        "title": clean_str(str(xhs["title"])),
        "points": [clean_str(str(p)) for p in xhs["points"][:3]],
        "hashtags": [clean_str(str(h)) for h in xhs["hashtags"][:5]],
    }

    sp = item.get("shopeeTemplate") or {}
    item["shopeeTemplate"] = {
        "targetMarkets": [clean_str(str(m)) for m in sp.get("targetMarkets", ["中国台湾", "马来西亚"])],
        "titleTw": clean_copy_str(str(sp["titleTw"]), is_tw=True) if sp.get("titleTw") else clean_str(item["name"]),
        "titleEn": clean_copy_str(str(sp["titleEn"]), is_en=True),
        "titleZhExplain": clean_str(str(sp["titleZhExplain"])),
        "bullets": [
            {"en": clean_copy_str(str(b["en"]), is_en=True), "zh": clean_str(str(b["zh"]))}
            for b in sp["bullets"][:3]
        ],
    }

    if "copyDrafts" in item:
        drafts = sanitize_copy_drafts(item.get("copyDrafts"), item["id"])
        if drafts:
            item["copyDrafts"] = drafts
        else:
            item.pop("copyDrafts", None)
    return item


def validate_radar_item(item: dict, idx: int) -> dict:
    region = item.get("region") if item.get("region") in {"domestic", "global"} else ("domestic" if idx < 2 else "global")
    source_name = clean_str(str(item.get("sourceName", "")))
    return {
        "id": clean_str(str(item.get("id") or f"radar-{idx + 1}")),
        "region": region,
        "sourceName": source_name,
        "categoryLabel": clean_str(str(item.get("categoryLabel", ""))),
        "summary": clean_str(str(item.get("summary", ""))),
        "hotKeywords": [clean_str(str(k)) for k in (item.get("hotKeywords") or [])[:4]],
        "sourceLinks": validate_source_links(item.get("sourceLinks"), [source_name], max_links=4),
    }


def validate_micro_lesson(item: Any, date_slug: str) -> dict | None:
    if not isinstance(item, dict) or not str(item.get("title", "")).strip():
        return None
    points = [clean_str(str(p)) for p in (item.get("points") or [])[:3] if str(p).strip()]
    if len(points) < 2:
        return None
    return {
        "id": clean_str(str(item.get("id") or f"micro-{date_slug}")),
        "title": clean_str(str(item["title"])),
        "stage": clean_str(str(item.get("stage") or "准备上架")),
        "readTime": clean_str(str(item.get("readTime") or "2 分钟")),
        "points": points,
        "todayAction": clean_str(str(item.get("todayAction") or "")),
    }


# ---------------- Zero-Token 1688 Supply Cache & Probe ----------------

def load_supply_cache(path: Path = SUPPLY_CACHE_PATH) -> dict[str, dict[str, Any]]:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_supply_cache(cache: dict[str, dict[str, Any]], path: Path = SUPPLY_CACHE_PATH) -> None:
    path.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")


def _is_cache_fresh(entry: dict[str, Any], now_dt: datetime) -> bool:
    raw_ts = entry.get("fetchedAt")
    if not raw_ts:
        return False
    try:
        ts = datetime.fromisoformat(str(raw_ts))
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=CN_TZ)
    except ValueError:
        return False
    age = now_dt - ts
    if entry.get("ok"):
        return age < timedelta(days=SUPPLY_CACHE_TTL_DAYS)
    return age < timedelta(hours=SUPPLY_FAIL_RETRY_HOURS)


def _extract_core_2char_tokens(product: dict[str, Any]) -> list[str]:
    text = " ".join([
        str(product.get("name") or ""),
        str(product.get("subCategory") or ""),
        " ".join(str(k) for k in (product.get("sourcingKeywords") or [])),
    ])
    text = re.sub(r"[（(][^）)]*[）)]", " ", text)
    tokens: list[str] = []
    seen: set[str] = set()
    for chunk in re.split(r"[\s·•、，,/（）()\[\]：:|]+", text):
        if not chunk:
            continue
        low = chunk.lower()
        for m in re.findall(r"[a-z]{3,}", low):
            if m not in KEYWORD_STOP_TERMS and m not in seen:
                tokens.append(m)
                seen.add(m)
        for cn in re.findall(r"[\u4e00-\u9fff]{2,}", chunk):
            if len(cn) == 2:
                if cn not in KEYWORD_STOP_TERMS and cn not in seen:
                    tokens.append(cn)
                    seen.add(cn)
            else:
                for i in range(len(cn) - 1):
                    seg = cn[i : i + 2]
                    if seg not in KEYWORD_STOP_TERMS and seg not in seen:
                        tokens.append(seg)
                        seen.add(seg)
    return tokens


def _extract_1688_suggest_counts(raw_signals: dict[str, Any]) -> dict[str, int]:
    for ch in raw_signals.get("channels") or []:
        if ch.get("id") == "ali1688_suggest" and isinstance(ch.get("offerCounts"), dict):
            return {
                str(k): int(v)
                for k, v in ch["offerCounts"].items()
                if isinstance(v, (int, float)) and v > 0
            }
    return {}


def _match_offer_count_for_product(product: dict[str, Any], suggest_counts: dict[str, int]) -> int | None:
    if not suggest_counts:
        return None
    prod_tokens = set(_extract_core_2char_tokens(product))
    best_count: int | None = None
    best_hits = 0
    for term, count in suggest_counts.items():
        hits = sum(1 for tok in prod_tokens if len(tok) >= 2 and tok in term.lower())
        if hits >= 2 or (hits >= 1 and len(term) <= 4 and any(t in term for t in prod_tokens if len(t) == 2)):
            if hits > best_hits or (hits == best_hits and (best_count is None or count > best_count)):
                best_hits = hits
                best_count = count
    return best_count


def _build_probe_query(product: dict[str, Any]) -> str:
    core_noun = str(product.get("coreNoun") or "").strip()
    if core_noun:
        return core_noun
    kws = [str(k).strip() for k in (product.get("sourcingKeywords") or []) if str(k).strip()]
    if kws:
        # Use concise primary query so 1688 returns a healthy sample of offers
        parts = re.split(r"\s+", kws[0])
        q = " ".join(parts[:2]).strip()
        if q:
            return q
    return re.sub(r"[（(][^）)]*[）)]", "", str(product.get("name") or "")).strip()


def get_or_probe_supply(
    product: dict[str, Any],
    cache: dict[str, dict[str, Any]],
    *,
    probes_used: int = 0,
    max_new_probes: int = 6,
    delay: float = 1.1,
    suggest_counts: dict[str, int] | None = None,
) -> tuple[dict[str, Any], int]:
    """Return (supply_info, updated_probes_used) using 7-day cache + polite 1688 probe budget."""
    query = _build_probe_query(product)
    key = query.lower()
    now_dt = datetime.now(CN_TZ)
    entry: dict[str, Any] | None = None

    cached = cache.get(key)
    if isinstance(cached, dict) and _is_cache_fresh(cached, now_dt):
        entry = dict(cached)
        entry["fromCache"] = True
    elif probes_used < max_new_probes and query:
        if probes_used > 0 and delay > 0:
            time.sleep(delay)
        probed = probe_1688_supply(query)
        probes_used += 1
        cache[key] = probed
        entry = dict(probed)
        entry["fromCache"] = False
    else:
        entry = {
            "ok": False,
            "query": query,
            "sampleCount": 0,
            "matchedCount": 0,
            "dropshipHintCount": 0,
            "priceConfidence": "low",
            "medianPrice": None,
            "p25Price": None,
            "p75Price": None,
            "fetchedAt": now_dt.isoformat(timespec="seconds"),
            "fromCache": False,
        }

    offer_count = _match_offer_count_for_product(product, suggest_counts or {})
    if offer_count is not None:
        entry["offerCountTotal"] = offer_count
    return entry, probes_used


# ---------------- Micro-Subcategory Bucketing ----------------

def get_micro_bucket(product: dict[str, Any]) -> str:
    blob = f"{product.get('subCategory', '')} {product.get('name', '')}"
    for bucket, pat in MICRO_BUCKET_RULES:
        if pat.search(blob):
            return bucket
    return "空间收纳" if "收纳" in blob else "日用杂货"


def analyze_micro_buckets(products: list[dict[str, Any]]) -> dict[str, Any]:
    global_counts: Counter[str] = Counter()
    cat_counts: Counter[tuple[str, str]] = Counter()
    for p in products:
        b = get_micro_bucket(p)
        global_counts[b] += 1
        cat_counts[(p.get("category", ""), b)] += 1
    return {"global": global_counts, "perCategory": cat_counts}


# ---------------- Seasonal Matching & 100-Point Scoring ----------------

def match_active_peak(product: dict[str, Any], active_peaks: list[dict[str, Any]]) -> dict[str, Any] | None:
    blob = " ".join([
        str(product.get("name") or ""),
        str(product.get("subCategory") or ""),
        " ".join(str(k) for k in (product.get("sourcingKeywords") or [])),
    ])
    matched_peaks: list[dict[str, Any]] = []
    for peak in active_peaks:
        pname = str(peak.get("name", ""))
        for rule_name, pat in SEASON_MATCH_RULES:
            if rule_name in pname or pname in rule_name:
                if pat.search(blob):
                    matched_peaks.append(peak)
                    break
    if not matched_peaks:
        return None
    # Prefer stocking/early-bird peaks over fading peaks when a product bridges both (e.g. 年末聚会+新年)
    best = max(
        matched_peaks,
        key=lambda pk: (
            1 if 20 <= pk.get("daysUntil", 999) <= 55 else (0 if pk.get("daysUntil", 999) >= 12 else -1),
            -abs(pk.get("daysUntil", 999) - 38),
        ),
    )
    return best


def _resolve_active_peaks(raw_signals: dict[str, Any], date_ref: str) -> list[dict[str, Any]]:
    peaks = raw_signals.get("active_peaks")
    if isinstance(peaks, list) and peaks:
        return peaks
    try:
        ref_date = date.fromisoformat(date_ref[:10])
    except ValueError:
        ref_date = datetime.now(CN_TZ).date()
    return get_active_season_peaks(ref_date)


def _format_slim_peaks(active_peaks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "name": p["name"],
            "daysUntil": int(p["daysUntil"]),
            "markets": list(p.get("markets", [])),
            "phase": str(p.get("phase", "")).replace("提前备货期", "提前测款期"),
        }
        for p in active_peaks
    ]


def _count_demand_resonance(product: dict[str, Any], raw_signals: dict[str, Any]) -> tuple[int, list[str], bool, bool]:
    """Return (score_0_25, matched_channel_labels, has_cn_gl_resonance, overseas_buzz_matched)."""
    tokens = _extract_core_2char_tokens(product)
    # Remove ultra-common single-purpose modifiers so unrelated suggestions don't false-match
    noise_toks = {"收纳", "厨房", "好物", "用品", "工具", "配件", "桌面", "便携", "家用", "透明", "折叠", "加厚", "硅胶", "防滑", "羊羔", "绒保", "毛绒", "可爱", "款式", "颜色"}
    specific_tokens = [t for t in tokens if t not in noise_toks]
    broad_tokens = [t for t in tokens if t in {"收纳", "厨房", "清洁", "保暖", "发夹", "抓夹", "宠物", "红包", "窗花", "日历", "笔袋", "粉扑", "削皮", "开罐", "烤盘", "护膝"}]
    search_tokens = specific_tokens if len(specific_tokens) >= 2 else tokens

    matched_ids: set[str] = set()
    matched_labels: list[str] = []
    domestic_hit = False
    global_hit = False
    overseas_corpus: list[str] = []

    for ch in raw_signals.get("channels") or []:
        cid = str(ch.get("id") or "")
        kws = [str(k) for k in (ch.get("keywords") or [])]
        if not kws:
            continue
        blob = " ".join(kws).lower()
        if ch.get("region") == "global":
            overseas_corpus.append(blob)

        # Require >=1 specific token hit or >=2 broad hits for precision
        spec_hits = sum(1 for t in search_tokens if t in blob)
        broad_hits = sum(1 for t in broad_tokens if t in blob)
        # Also allow targeted English keyword matching for global channels
        en_hit = False
        if ch.get("region") == "global":
            sp_en = str((product.get("shopeeTemplate") or {}).get("titleEn") or "").lower()
            en_words = [
                w for w in re.findall(r"[a-z]{4,}", sp_en)
                if w not in {"with", "from", "size", "free", "mini", "cute", "home", "your", "soft", "warm", "pack", "gift", "multi", "year", "2027"}
            ]
            en_hits = sum(1 for w in set(en_words) if w in blob)
            if en_hits >= 1:
                en_hit = True

        if spec_hits >= 2 or (spec_hits >= 1 and broad_hits >= 1) or en_hit or (cid == "taobao" and spec_hits >= 1):
            matched_ids.add(cid)
            label = {
                "taobao": "淘宝搜索",
                "ali1688_suggest": "1688供给词",
                "baidu_suggest": "百度意图",
                "google_shopping_suggest": "Shopee搜索",
                "reddit": "Reddit社区",
                "google_trends_sea": "SEA热搜",
                "douyin": "抖音热点",
                "baidu": "百度热点",
                "toutiao": "头条热点",
                "x_trends": "X趋势",
            }.get(cid, cid)
            matched_labels.append(label)
            if cid in HIGH_INTENT_DOMESTIC_IDS or ch.get("region") == "domestic":
                domestic_hit = True
            if cid in HIGH_INTENT_GLOBAL_IDS or ch.get("region") == "global":
                global_hit = True

    high_intent_count = len(matched_ids & (HIGH_INTENT_DOMESTIC_IDS | HIGH_INTENT_GLOBAL_IDS))
    total_count = len(matched_ids)
    cn_gl_resonance = domestic_hit and global_hit

    if total_count >= 3 or (cn_gl_resonance and high_intent_count >= 2):
        score = 25
    elif total_count == 2:
        score = 21
    elif total_count == 1:
        score = 15
    else:
        score = 8

    # +2 bonus (cap 25) if overseasBuzz aligns with overseas signals
    buzz_matched = False
    buzz = str(product.get("overseasBuzz") or "").lower()
    if buzz and overseas_corpus:
        global_blob = " ".join(overseas_corpus)
        buzz_tokens = [
            w for w in re.findall(r"[a-z]{4,}|[\u4e00-\u9fff]{2}", buzz)
            if w not in {"海外", "社区", "热议", "讨论", "买家", "适合", "国内", "趋势", "需求", "市场", "东南亚", "reddit"}
        ]
        # Map common Chinese buzz nouns to EN equivalents for real cross-language alignment
        zh_to_en = {
            "厨房": "kitchen", "收纳": "organiz", "冰箱": "fridge", "抽屉": "drawer",
            "清洁": "clean", "刷": "brush", "头发": "hair", "干发": "hair",
            "红包": "cny", "新年": "new year", "圣诞": "christmas", "化妆": "makeup",
            "包": "bag", "旅行": "travel", "开罐": "opener", "削皮": "peeler",
            "防潮": "humid", "除霉": "mold", "租房": "rental", "省钱": "budget",
        }
        for tok in set(buzz_tokens):
            if tok in global_blob or (tok in zh_to_en and zh_to_en[tok] in global_blob):
                buzz_matched = True
                break
        if buzz_matched:
            score = min(25, score + 2)

    return score, matched_labels, cn_gl_resonance, buzz_matched


def _score_1688_supply(product: dict[str, Any], supply_info: dict[str, Any] | None) -> tuple[int, str, float | None]:
    """Return (score_0_20, note, verified_median_if_sane)."""
    info = supply_info or {}
    offer_total = info.get("offerCountTotal")
    probe_ok = bool(info.get("ok"))
    sample_count = int(info.get("sampleCount") or 0)
    matched_count = int(info.get("matchedCount") or 0)
    median_price = info.get("medianPrice")
    price_confidence = str(info.get("priceConfidence") or ("low" if (probe_ok and matched_count < 3) else "medium"))
    dropship_hints = int(info.get("dropshipHintCount") or 0)
    cost_min = float(product.get("costMin") or 0)
    cost_max = float(product.get("costMax") or max(cost_min, 1.0))

    if offer_total is None and not probe_ok:
        return 12, "1688暂未采样，先给中性分", None

    # Supply density (10 pts)
    if offer_total is not None:
        if 1000 <= offer_total <= 50000:
            density = 10
        elif 50001 <= offer_total <= 200000:
            density = 7
        elif offer_total > 200000:
            density = 4
        elif 500 <= offer_total < 1000:
            density = 5
        else:
            density = 3
    elif probe_ok:
        if sample_count >= 25 and matched_count >= 8:
            density = 8
        elif sample_count >= 10:
            density = 6
        else:
            density = 3
    else:
        density = 6

    # Wholesale price sanity (10 pts) — never mix low-confidence / unverified medians
    sane_median: float | None = None
    if probe_ok and median_price is not None and price_confidence != "low" and matched_count >= 3:
        mp = float(median_price)
        if cost_min * 0.7 <= mp <= cost_max * 1.2:
            price_pts = 10
            sane_median = mp
            note = f"1688中位价¥{mp:.1f}贴合区间"
        elif cost_min * 0.45 <= mp <= cost_max * 1.45:
            price_pts = 6
            sane_median = mp
            note = f"1688中位价¥{mp:.1f}小幅波动"
        elif mp > cost_max * 1.5:
            price_pts = 2
            note = f"1688均价偏高(¥{mp:.1f})需比价"
        else:
            price_pts = 4
            note = f"1688低价样本多(¥{mp:.1f})防套路"
    elif probe_ok and price_confidence == "low":
        price_pts = 6
        note = "1688有效样本偏少，中性计分"
    else:
        price_pts = 6
        note = "供给密度健康" if density >= 7 else "需复核1688一件代发价"

    # Dropship readiness bonus (cap total supply dim at 20 pts)
    dropship_bonus = 2 if dropship_hints >= 5 else (1 if dropship_hints >= 2 else 0)
    if dropship_bonus > 0 and "代发" not in note:
        note = f"{note}，支持代发"

    return min(20, density + price_pts + dropship_bonus), note, sane_median


def _build_hit_angle(meta: dict[str, Any]) -> str:
    """Choose a concise 6-10 char Chinese hitAngle reflecting the top two strengths."""
    candidates: list[tuple[int, str]] = []
    if meta["peak_days"] is not None and 20 <= meta["peak_days"] <= 55:
        candidates.append((100, "提前卡位"))
    if meta["cn_gl_resonance"]:
        candidates.append((95, "海外共振"))
    elif meta["demand_score"] >= 21:
        candidates.append((86, "多源验证"))
    if meta["markup_pts"] >= 10 and meta["margin_pct"] >= 55:
        candidates.append((88, "利润充足"))
    if meta["weight_g"] <= 130 and meta["pure_cargo"]:
        candidates.append((84, "轻普货"))
    if meta["bundle_ok"]:
        candidates.append((82, "高凑单"))
    if meta["peak_days"] is None:
        candidates.append((78, "常青刚需"))
    if meta["visual_hits"] >= 2:
        candidates.append((76, "易出片"))
    if meta["no_size"] and meta["pure_cargo"]:
        candidates.append((72, "低退货"))
    if meta["margin_pct"] < 38 or meta["weight_g"] > 350:
        candidates.append((92, "需控成本"))

    candidates.sort(key=lambda x: x[0], reverse=True)
    picked: list[str] = []
    for _, label in candidates:
        if label not in picked:
            picked.append(label)
        if len(picked) == 2:
            break
    if len(picked) < 2:
        picked = (picked + ["常青刚需", "低退货"])[:2]
    angle = f"{picked[0]} · {picked[1]}"
    return clean_str(angle)


def _clamp_reason(text: str) -> str:
    s = clean_str(text).replace("；", "，")
    if len(s) > 26:
        s = s[:25].rstrip("，, ") + "。"
    return s


def _build_selection_reasons(meta: dict[str, Any]) -> list[str]:
    """Build exactly 3 grounded plain-Chinese bullets (12-26 chars each)."""
    # Bullet 1: Seasonal lead-time or multi-source demand
    if meta["peak_name"] is not None and meta["peak_days"] is not None:
        days = meta["peak_days"]
        pname = meta["peak_name"].split()[0]
        if days <= 11:
            b1 = f"距{pname}仅{days}天，尾声期慎测款"
        elif 20 <= days <= 55:
            b1 = f"距{pname}{days}天，正处上新测款期"
        elif days > 55:
            b1 = f"距{pname}{days}天，可早鸟测款"
        else:
            b1 = f"距{pname}{days}天，支持1件代发先测款"
    elif meta["cn_gl_resonance"]:
        b1 = f"命中{meta['channel_count']}个渠道，国内海外共振"
    elif meta["channel_count"] >= 2:
        b1 = f"命中{meta['channel_count']}个高意图搜索渠道"
    elif meta["channel_count"] == 1:
        if "趋势" in meta["top_channel"] or "热点" in meta["top_channel"]:
            b1 = f"匹配{meta['top_channel']}消费讨论词"
        else:
            b1 = f"匹配{meta['top_channel']}真实搜索词"
    else:
        b1 = "常青居家刚需，非节令更稳卖"

    # Bullet 2: Margin / markup / 1688 median price
    markup = meta["markup_ratio"]
    margin = meta["margin_pct"]
    sane_med = meta["sane_median"]
    if margin < 38:
        b2 = f"当前毛利仅{margin}%，需压价或组双件"
    elif sane_med is not None:
        b2 = f"1688中位价¥{sane_med:.1f}，倍率{markup:.1f}x"
    elif meta["probe_ok"] and meta.get("price_confidence") != "low" and meta["median_price"] is not None and meta["median_price"] > meta["cost_max"] * 1.5:
        b2 = f"1688均价¥{meta['median_price']:.1f}偏高，须先比价"
    else:
        b2 = f"成本均价¥{meta['ref_cost']:.1f}，倍率{markup:.1f}x毛利{margin}%"

    # Bullet 3: Fulfillment / weight / low-return / bundle
    wg = meta["weight_g"]
    if not meta["pure_cargo"]:
        b3 = f"含敏感属性，跨境前先确认渠道"
    elif wg > 350:
        b3 = f"{wg}g偏重占运费，留意抛重计费"
    elif wg <= 120 and meta["bundle_ok"]:
        b3 = f"{wg}g轻普货组合装，易摊薄运费"
    elif wg <= 200 and meta["no_size"] and meta["bundle_ok"]:
        b3 = f"{wg}g普货免尺码，凑单低退货"
    elif wg <= 250 and meta["no_size"]:
        b3 = f"{wg}g纯普货免尺码，低退货好发"
    elif wg <= 350 and meta["no_size"]:
        b3 = f"{wg}g普货免尺码，建议控包材体积"
    else:
        b3 = f"{wg}g普货，发货前核对尺寸规格"

    reasons = [_clamp_reason(b1), _clamp_reason(b2), _clamp_reason(b3)]
    # Ensure minimum 12 chars readability
    for i, r in enumerate(reasons):
        if len(r) < 12:
            if i == 0:
                reasons[i] = f"{r}，需求较稳"
            elif i == 1:
                reasons[i] = f"{r}，留足定价余量"
            else:
                reasons[i] = f"{r}，方便日常打包"
    return reasons


def compute_selection_score(
    product: dict[str, Any],
    active_peaks: list[dict[str, Any]],
    raw_signals: dict[str, Any],
    supply_info: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Deterministic 5-dimension 100-point product score with plain-Chinese hitAngle & selectionReasons."""
    # Dim 1: 需求真实度与多源共振 (0-25)
    dim1, matched_labels, cn_gl_res, _ = _count_demand_resonance(product, raw_signals)

    # Dim 2: 1688 供给与竞争甜点 (0-20)
    dim2, supply_note, sane_median = _score_1688_supply(product, supply_info)

    # Dim 3: 利润倍率与价格带 (0-25)
    cost_min = float(product.get("costMin") or 0)
    cost_max = float(product.get("costMax") or cost_min)
    suggested_price = float(product.get("suggestedPrice") or 0)
    margin_pct = int(round(float(product.get("marginPercent") or 0)))
    platform = str(product.get("platform") or "both")
    ref_cost = sane_median if sane_median is not None else max((cost_min + cost_max) / 2.0, 0.1)
    markup_ratio = suggested_price / max(ref_cost, 0.1)

    if platform == "xiaohongshu":
        if markup_ratio >= 3.2:
            markup_pts = 12
        elif markup_ratio >= 2.5:
            markup_pts = 10
        elif markup_ratio >= 2.0:
            markup_pts = 6
        else:
            markup_pts = 2
    else:
        if markup_ratio >= 3.8:
            markup_pts = 12
        elif markup_ratio >= 3.2:
            markup_pts = 10
        elif markup_ratio >= 2.6:
            markup_pts = 6
        else:
            markup_pts = 2

    if margin_pct >= 55:
        margin_pts = 8
    elif margin_pct >= 45:
        margin_pts = 6
    elif margin_pct >= 38:
        margin_pts = 3
    else:
        margin_pts = 0

    if 15.9 <= suggested_price <= 49.9:
        band_pts = 5
    elif 12.0 <= suggested_price <= 79.0:
        band_pts = 3
    else:
        band_pts = 1

    dim3 = markup_pts + margin_pts + band_pts

    # Dim 4: 履约轻小与低退货风险 (0-15)
    weight_g = int(round(float(product.get("weightGrams") or 999)))
    if weight_g <= 120:
        wt_pts = 7
    elif weight_g <= 200:
        wt_pts = 6
    elif weight_g <= 250:
        wt_pts = 5
    elif weight_g <= 350:
        wt_pts = 2
    else:
        wt_pts = 0

    pure_cargo = not _is_sensitive_cargo(product)
    cargo_pts = 4 if pure_cargo else 0

    name_str = str(product.get("name") or "")
    no_size = not bool(SIZING_RISK_RE.search(name_str))
    bundle_ok = bool(BUNDLE_FRIENDLY_RE.search(name_str))
    dim4 = wt_pts + cargo_pts + (2 if no_size else 0) + (2 if bundle_ok else 0)

    # Dim 5: 节令提前卡位与视觉传播 (0-15)
    peak = match_active_peak(product, active_peaks)
    if peak is not None:
        days_until = int(peak["daysUntil"])
        if 20 <= days_until <= 55:
            season_pts = 10
        elif 56 <= days_until <= 75:
            season_pts = 7
        elif 12 <= days_until <= 19:
            season_pts = 6
        else:
            season_pts = 1
    else:
        season_pts = 6

    vis_blob = f"{name_str} {product.get('reason', '')} {product.get('inspectionTip', '')}"
    visual_hits = sum(1 for kw in VISUAL_PAIN_KEYWORDS if kw in vis_blob)
    vis_pts = 5 if visual_hits >= 2 else (3 if visual_hits == 1 else 1)
    dim5 = season_pts + vis_pts

    total = max(35, min(98, dim1 + dim2 + dim3 + dim4 + dim5))

    meta = {
        "demand_score": dim1,
        "channel_count": len(matched_labels),
        "top_channel": matched_labels[0] if matched_labels else "",
        "cn_gl_resonance": cn_gl_res,
        "supply_score": dim2,
        "supply_note": supply_note,
        "probe_ok": bool((supply_info or {}).get("ok")),
        "price_confidence": str((supply_info or {}).get("priceConfidence") or ("low" if (supply_info or {}).get("matchedCount", 0) < 3 else "medium")),
        "dropship_hints": int((supply_info or {}).get("dropshipHintCount") or 0),
        "median_price": (supply_info or {}).get("medianPrice"),
        "sane_median": sane_median,
        "cost_max": cost_max,
        "ref_cost": ref_cost,
        "markup_ratio": markup_ratio,
        "markup_pts": markup_pts,
        "margin_pct": margin_pct,
        "weight_g": weight_g,
        "pure_cargo": pure_cargo,
        "no_size": no_size,
        "bundle_ok": bundle_ok,
        "peak_name": peak["name"] if peak else None,
        "peak_days": int(peak["daysUntil"]) if peak else None,
        "visual_hits": visual_hits,
    }

    return {
        "selectionScore": total,
        "hitAngle": _build_hit_angle(meta),
        "selectionReasons": _build_selection_reasons(meta),
        "microBucket": get_micro_bucket(product),
        "matchedPeak": peak,
        "pureCargo": pure_cargo,
        "breakdown": {
            "demand": dim1,
            "supply": dim2,
            "profit": dim3,
            "fulfillment": dim4,
            "seasonVisual": dim5,
        },
        "matchedChannels": matched_labels,
    }


def apply_score_to_product(
    product: dict[str, Any],
    score_res: dict[str, Any],
) -> dict[str, Any]:
    product["selectionScore"] = int(score_res["selectionScore"])
    product["hitAngle"] = clean_str(str(score_res["hitAngle"]))
    product["selectionReasons"] = [clean_str(str(r)) for r in score_res["selectionReasons"][:3]]
    product["heatScore"] = max(60, min(99, int(score_res["selectionScore"])))
    return product


# ---------------- 4-Level Delta Replacement Priority ----------------

def _is_protected_48h(product: dict[str, Any], ref_date: date) -> bool:
    added = str(product.get("addedAt") or "")[:10]
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", added):
        return False
    try:
        dt = date.fromisoformat(added)
    except ValueError:
        return False
    return (ref_date - dt).days < 2


def rank_replacement_targets(
    products: list[dict[str, Any]],
    active_peaks: list[dict[str, Any]],
    ref_date_str: str,
) -> list[dict[str, Any]]:
    """
    Rank existing products by 4-level Delta replacement priority:
      1) Fading season (matchedPeak.daysUntil <= 10)
      2) Sensitive cargo / heavy (>350g) / low margin (<38%)
      3) Over-cap micro-bucket (>3 global or >2 per category), lowest selectionScore
      4) Lowest selectionScore outside 48h protection window
    """
    try:
        ref_date = date.fromisoformat(ref_date_str[:10])
    except ValueError:
        ref_date = datetime.now(CN_TZ).date()

    bucket_stats = analyze_micro_buckets(products)
    ranked: list[dict[str, Any]] = []

    for p in products:
        score = int(p.get("selectionScore") or p.get("heatScore") or 70)
        cat = str(p.get("category") or "")
        bucket = get_micro_bucket(p)
        peak = match_active_peak(p, active_peaks)
        is_sensitive = _is_sensitive_cargo(p)
        weight_g = int(round(float(p.get("weightGrams") or 0)))
        margin_pct = int(round(float(p.get("marginPercent") or 0)))

        over_global = bucket_stats["global"][bucket] > 3
        over_cat = bucket_stats["perCategory"][(cat, bucket)] > 2
        protected = _is_protected_48h(p, ref_date)

        level = 4
        reason = "分值靠后"
        if peak is not None and int(peak["daysUntil"]) <= 10:
            level = 1
            reason = f"{peak['name']}仅剩{peak['daysUntil']}天"
        elif is_sensitive or weight_g > 350 or margin_pct < 38:
            level = 2
            flags = []
            if is_sensitive:
                flags.append("含敏感属性")
            if weight_g > 350:
                flags.append(f"偏重{weight_g}g")
            if margin_pct < 38:
                flags.append(f"低毛利{margin_pct}%")
            reason = " / ".join(flags)
        elif over_global or over_cat:
            level = 3
            reason = f"细分扎堆({bucket}·类内{bucket_stats['perCategory'][(cat, bucket)]}/总{bucket_stats['global'][bucket]})"
        elif protected:
            level = 5
            reason = "48h内新品保护"

        ranked.append({
            "id": p["id"],
            "name": p["name"],
            "category": cat,
            "score": score,
            "bucket": bucket,
            "level": level,
            "reason": reason,
        })

    ranked.sort(key=lambda r: (r["level"], r["score"], r["id"]))
    return ranked


def build_compact_roster(products: list[dict[str, Any]]) -> str:
    """Compact id | name | category | bucket | score."""
    return "\n".join(
        f"{p['id']} | {p['name']} | {p['category']} | {get_micro_bucket(p)} | {p.get('selectionScore', p.get('heatScore', 0))}"
        for p in products
    )


def _find_upcoming_gap_note(products: list[dict[str, Any]], active_peaks: list[dict[str, Any]], ref_date_str: str) -> str:
    try:
        ref_date = date.fromisoformat(ref_date_str[:10])
    except ValueError:
        ref_date = datetime.now(CN_TZ).date()

    # Check active peaks + near-horizon peaks (e.g. Hari Raya within 85d)
    near_peaks = list(active_peaks)
    for spec_name, iso, markets in [
        ("斋月 Ramadan", "2027-02-08", "MY/SG/ID"),
        ("开斋节 Hari Raya", "2027-03-10", "MY/SG"),
        ("泰国宋干节 Songkran", "2027-04-13", "TH"),
    ]:
        if any(spec_name in str(p.get("name", "")) for p in near_peaks):
            continue
        days = (date.fromisoformat(iso) - ref_date).days
        if 12 <= days <= 85:
            near_peaks.append({"name": spec_name, "daysUntil": days, "markets": markets.split("/")})

    gaps = []
    for pk in near_peaks:
        days = int(pk.get("daysUntil", 999))
        if days <= 11:
            continue
        hit = any(match_active_peak(p, [pk]) is not None for p in products)
        if not hit:
            mk = "/".join(pk.get("markets", []))
            gaps.append(f"{pk['name']}({days}d·{mk})")
    return "、".join(gaps[:3]) if gaps else "无明显空缺，按细分类目轮换补强"


def build_delta_prompt(compact_signals: str, existing: dict[str, Any], raw_signals: dict[str, Any] | None = None) -> str:
    raw = raw_signals or {}
    now_str = raw.get("collectedAt") or existing.get("updatedAt") or datetime.now(CN_TZ).strftime("%Y-%m-%d %H:%M")
    today_label = now_str[:10].replace("-", "年", 1).replace("-", "月", 1) + "日"
    products = existing.get("products", [])
    active_peaks = _resolve_active_peaks(raw, now_str)
    roster = build_compact_roster(products)
    targets = rank_replacement_targets(products, active_peaks, now_str)[:6]
    targets_text = "\n".join(
        f"P{t['level']} {t['id']} | {t['name']} | {t['score']}分 | {t['reason']}"
        for t in targets
    )
    bucket_counts = analyze_micro_buckets(products)["global"]
    bucket_summary = " ".join(f"{k}:{v}" for k, v in bucket_counts.most_common())
    gap_note = _find_upcoming_gap_note(products, active_peaks, now_str)
    prev_lessons = " / ".join(
        l.get("title", "") for l in existing.get("dailyMicroLessons", [])[:5]
    )

    return f"""你是「好货风向标」每日选品主编（增量更新模式）。读者是独立店主，口吻平等、干练、通俗实用；严禁“爸妈/老人/中老年/孩子/别慌”等词，严禁长破折号 —。
今天：{today_label}（北京时间）。

今日高意图压缩信号（已去噪，含真实来源 URL）：
{compact_signals.strip()}

现有 24 款清单（id | 名称 | 分类 | 细分 | 评分）：
{roster}

细分布局（软上限：全站同类<=3，单类目<=2）：{bucket_summary}
节日空缺提醒：{gap_note}
优先替换候选（Python按四级规则排出）：
{targets_text}

近期微课标题（避免重复）：{prev_lessons}

请**仅输出一个合法增量 JSON 对象**（不重写未变动商品）：
1. `seasonTheme`（<=20字）、`dailyDigest`（2句干练导读，80-110字）。
2. `radarHighlights`（4 条：2 domestic + 2 global，仅提炼消费选品动向，每条带 `sourceLinks`: 2-3 个真实 `https://` 链接，`label` 2-8 字）。
3. `heatUpdates`: 字典，仅更新保留商品的新热度（60-99 整数）。
4. `replaceProducts`: 输出 **3-6 款**高潜力轻小普货（无液体无电池<=250g优先，**支持一件代发先测款，禁囤货/备货诱导**；沿用被替换槽位 `id` 保持每类 8 款，优先补齐节日空缺并避开已扎堆细分），每款含完整字段（含 `coreNoun` 2-6字精准核心词、`mustRejectNouns` 0-3个易混淆排除词、`sourceLinks`、`overseasBuzz`、台湾繁体 `titleTw`、`titleEn` 与逐词中文解释 `titleZhExplain` 及 `copyDrafts`）。非季节刚需款若评分无明显提升会被程序退回。
5. `newMicroLesson`: 新增 **1 篇**3 分钟微课（3 条实用干货 + 1 件今天能做的小事）。

`copyDrafts` 规范：
- 口语短句 8-22 字，禁 AI 套话/感叹号滥用/破折号/年龄说教词/广告法极限词（绝绝子/yyds/救命/神器/万能/第一/最好/100%/永久/根治等）。
- `xhsHooks.unbox`/`pain` 各 40-70 字写具体手感与动作；`caveat` 18-38 字写买家诚实边界/保养提醒。
- `twNote` 用地道台湾繁体（矽膠/流理台/氣炸鍋/紅包袋/魔鬼氈/品質/出貨/聊聊），禁假「台灣現貨」，提跨境 5-10 天或规格要点。
- `seaNote` 15-28 词自然英语（禁 Hi dear/Dear valued customer/rest assured），配 `seaNoteZh` 大白话中文。

JSON 结构：
{{
  "seasonTheme": "...",
  "dailyDigest": "...",
  "radarHighlights": [
    {{
      "id": "radar-domestic-ec",
      "region": "domestic",
      "sourceName": "国内电商搜索",
      "categoryLabel": "...",
      "summary": "...",
      "hotKeywords": ["词1","词2","词3","词4"],
      "sourceLinks": [{{"label":"淘宝热搜","url":"https://www.taobao.com/"}},{{"label":"1688货源","url":"https://www.1688.com/"}}]
    }}
  ],
  "heatUpdates": {{"home-1": 86, "shopee-5": 95}},
  "replaceProducts": [
    {{
      "id": "shopee-4",
      "name": "商品名",
      "image": "./images/products/shopee-4.jpg",
      "category": "shopee",
      "subCategory": "二级分类",
      "platform": "shopee",
      "rating": 5,
      "heatScore": 90,
      "trendStage": "rising",
      "sourceChannels": ["Shopee搜索","1688货源"],
      "sourceLinks": [{{"label":"虾皮台湾","url":"https://shopee.tw/"}},{{"label":"1688货源","url":"https://www.1688.com/"}}],
      "overseasBuzz": "一句海外趋势观察",
      "reason": "2-3句推荐理由",
      "costMin": 4.0, "costMax": 7.5, "suggestedPrice": 24.9,
      "profitMin": 12.0, "profitMax": 16.0, "marginPercent": 58,
      "weightGrams": 120, "dropshipFriendly": true,
      "coreNoun": "2-6字核心品名",
      "mustRejectNouns": ["易混词1"],
      "sourcingKeywords": ["关键词1","关键词2","关键词3"],
      "inspectionTip": "验货要点",
      "pitfallTip": "避坑提醒",
      "xhsTemplate": {{"title":"...","points":["...","...","..."],"hashtags":["#1","#2","#3","#4","#5"]}},
      "shopeeTemplate": {{"targetMarkets":["中国台湾","马来西亚","新加坡"],"titleTw":"繁體標題","titleEn":"English SEO Title","titleZhExplain":"整句意思：...；逐词解释：...","bullets":[{{"en":"...","zh":"..."}}]}},
      "copyDrafts": {{"xhsHooks":{{"unbox":"2句真实开箱手感细节","pain":"2句生活痛点与省掉的折腾","caveat":"1句买家诚实边界/保养提醒"}},"twNote":"1-2句地道繁體跨境或規格補充","seaNote":"1-2 crisp natural English sentences","seaNoteZh":"大白话中文意思"}}
    }}
  ],
  "newMicroLesson": {{"id":"micro-YYYYMMDD","title":"15字以内","stage":"准备上架","readTime":"2 分钟","points":["...","...","..."],"todayAction":"..."}}
}}"""


def extract_json_object(raw_text: str) -> dict:
    fenced = re.search(r"```(?:json)?\s*(\{[\s\S]*\})\s*```", raw_text)
    if fenced:
        return json.loads(fenced.group(1))
    start = raw_text.find("{")
    end = raw_text.rfind("}")
    if start >= 0 and end > start:
        return json.loads(raw_text[start : end + 1])
    raise ValueError("No JSON object found in Helium response")


def call_helium(prompt: str, model: str) -> tuple[dict, str]:
    agy_bin = shutil.which("agy") or str(Path.home() / ".local" / "bin" / "agy")
    cmd = [
        agy_bin,
        "--model",
        model,
        "--output-format",
        "text",
        "--disable-slash-commands",
        "--print-timeout",
        "180s",
        "--print",
        prompt,
    ]
    print(f"Invoking Helium ({model}) Delta mode (~{estimate_tokens(prompt)} input tokens)...")
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=200)
    if proc.returncode != 0:
        raise RuntimeError(f"agy exited with {proc.returncode}: {proc.stderr[:400]}")
    raw_out = proc.stdout
    print(f"Received Helium Delta response (~{estimate_tokens(raw_out)} output tokens)")
    return extract_json_object(raw_out), raw_out


def rescore_all_products(
    payload: dict[str, Any],
    raw_signals: dict[str, Any],
    *,
    max_new_probes: int = 6,
    delay: float = 1.1,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Run 0-token 1688 probe (cached) + 100-point scoring across all products in payload."""
    date_ref = str(raw_signals.get("collectedAt") or payload.get("updatedAt") or datetime.now(CN_TZ).strftime("%Y-%m-%d %H:%M"))
    active_peaks = _resolve_active_peaks(raw_signals, date_ref)
    suggest_counts = _extract_1688_suggest_counts(raw_signals)
    cache = load_supply_cache()
    probes_used = 0
    probe_hits = 0
    cache_hits = 0
    offer_matches = 0

    products: list[dict[str, Any]] = []
    scores: list[int] = []

    for orig in payload.get("products", []):
        p = dict(orig)
        supply_info, probes_used = get_or_probe_supply(
            p,
            cache,
            probes_used=probes_used,
            max_new_probes=max_new_probes,
            delay=delay,
            suggest_counts=suggest_counts,
        )
        if supply_info.get("fromCache"):
            cache_hits += 1
        if supply_info.get("ok"):
            probe_hits += 1
        if supply_info.get("offerCountTotal") is not None:
            offer_matches += 1

        score_res = compute_selection_score(p, active_peaks, raw_signals, supply_info)
        apply_score_to_product(p, score_res)
        products.append(p)
        scores.append(int(p["selectionScore"]))

    save_supply_cache(cache)

    updated = {
        **payload,
        "activeSeasonPeaks": _format_slim_peaks(active_peaks),
        "selectionMethod": SELECTION_METHOD,
        "products": products,
    }
    stats = {
        "total": len(products),
        "newProbes": probes_used,
        "cacheHits": cache_hits,
        "probeOk": probe_hits,
        "offerCountMatches": offer_matches,
        "minScore": min(scores) if scores else 0,
        "maxScore": max(scores) if scores else 0,
        "avgScore": round(sum(scores) / len(scores), 1) if scores else 0.0,
    }
    return updated, stats


def merge_delta(
    existing: dict[str, Any],
    delta: dict[str, Any],
    now_str: str,
    fx_rates: dict[str, float],
    raw_signals: dict[str, Any] | None = None,
    *,
    max_new_probes: int = 6,
) -> dict[str, Any]:
    raw = raw_signals or {}
    active_peaks = _resolve_active_peaks(raw, now_str)
    suggest_counts = _extract_1688_suggest_counts(raw)
    cache = load_supply_cache()
    probes_used = 0
    date_slug = now_str[:10].replace("-", "")

    products = [dict(p) for p in existing.get("products", [])]
    by_id = {p["id"]: i for i, p in enumerate(products)}

    # 1. Apply lightweight heat updates (later harmonized with deterministic selectionScore)
    heat_updates = delta.get("heatUpdates") or {}
    if isinstance(heat_updates, dict):
        for pid, score in heat_updates.items():
            if pid in by_id:
                try:
                    products[by_id[pid]]["heatScore"] = max(60, min(99, int(round(float(score)))))
                except (TypeError, ValueError):
                    pass

    # Pre-rank replacement slots by 4-level priority
    ranked_targets = rank_replacement_targets(products, active_peaks, now_str)
    target_meta_by_id = {t["id"]: t for t in ranked_targets}

    # 2. Validate & apply 3-6 replacement/new products with score gating + 8/8/8 balance
    replaced_ids: set[str] = set()
    raw_replacements = delta.get("replaceProducts") or []
    for raw_p in raw_replacements[:8]:
        try:
            new_p = validate_product(dict(raw_p))
        except Exception as exc:
            print(f"[warn] skipped invalid replacement product ({raw_p.get('id')}): {exc}")
            continue
        if "copyDrafts" not in new_p:
            print(f"[warn] replacement product ({new_p['id']}) missing copyDrafts")

        pid = new_p["id"]
        cat = new_p["category"]
        cat_count = sum(1 for p in products if p["category"] == cat)

        # Pick target slot
        target_idx: int | None = None
        slot_id = pid
        if pid in by_id and products[by_id[pid]]["category"] == cat:
            target_idx = by_id[pid]
        elif cat_count < TARGET_PER_CATEGORY:
            if pid in by_id:
                slot_id = f"{cat}-{cat_count + 1}"
            new_p["id"] = slot_id
        else:
            # Prefer highest replacement priority (lowest level, lowest score) in this category
            eligible = [
                (i, p) for i, p in enumerate(products)
                if p["category"] == cat and p["id"] not in replaced_ids
            ]
            if not eligible:
                continue
            target_idx, target_p = min(
                eligible,
                key=lambda x: (
                    target_meta_by_id.get(x[1]["id"], {}).get("level", 4),
                    int(x[1].get("selectionScore") or x[1].get("heatScore") or 0),
                ),
            )
            slot_id = target_p["id"]

        # Score candidate with 1688 probe budget before accepting
        supply_info, probes_used = get_or_probe_supply(
            new_p,
            cache,
            probes_used=probes_used,
            max_new_probes=max_new_probes,
            delay=1.1,
            suggest_counts=suggest_counts,
        )
        new_score_res = compute_selection_score(new_p, active_peaks, raw, supply_info)
        new_score = int(new_score_res["selectionScore"])

        # Reject non-seasonal replacement if it fails to beat strong evergreen slot by >= 3 pts
        if target_idx is not None:
            old_p = products[target_idx]
            old_level = target_meta_by_id.get(old_p["id"], {}).get("level", 4)
            old_score = int(old_p.get("selectionScore") or compute_selection_score(old_p, active_peaks, raw, None)["selectionScore"])
            is_seasonal_cand = new_score_res["matchedPeak"] is not None
            if not is_seasonal_cand and old_level >= 3 and new_score < old_score + 3:
                print(
                    f"[skip] rejected weak non-seasonal replacement {new_p['name']} "
                    f"({new_score} < {old_p['id']} {old_score}+3)"
                )
                continue

        new_p["id"] = slot_id
        new_p["image"] = f"./images/products/{slot_id}.jpg"
        new_p["addedAt"] = now_str[:10]
        apply_score_to_product(new_p, new_score_res)

        if target_idx is not None:
            old_id = products[target_idx]["id"]
            if old_id != slot_id:
                by_id.pop(old_id, None)
            products[target_idx] = new_p
            by_id[slot_id] = target_idx
        else:
            products.append(new_p)
            by_id[slot_id] = len(products) - 1
        replaced_ids.add(slot_id)

    # Validate & rescore remaining existing products (cache-only when probe budget exhausted)
    validated_products: list[dict[str, Any]] = []
    for p in products:
        vp = validate_product(p)
        if vp["id"] not in replaced_ids:
            supply_info, probes_used = get_or_probe_supply(
                vp,
                cache,
                probes_used=probes_used,
                max_new_probes=max_new_probes,
                delay=1.1,
                suggest_counts=suggest_counts,
            )
            score_res = compute_selection_score(vp, active_peaks, raw, supply_info)
            apply_score_to_product(vp, score_res)
        validated_products.append(vp)

    save_supply_cache(cache)

    cat_rank = {"home": 0, "xiaohongshu": 1, "shopee": 2}
    def _sort_key(p: dict[str, Any]) -> tuple[int, int, str]:
        m = re.search(r"(\d+)$", p["id"])
        return (cat_rank.get(p["category"], 9), int(m.group(1)) if m else 99, p["id"])
    validated_products.sort(key=_sort_key)

    # 3. Radar highlights (4 items with sourceLinks)
    raw_radar = delta.get("radarHighlights")
    if isinstance(raw_radar, list) and len(raw_radar) >= 4:
        radar = [validate_radar_item(dict(r), i) for i, r in enumerate(raw_radar[:4])]
    else:
        radar = [validate_radar_item(dict(r), i) for i, r in enumerate((existing.get("radarHighlights") or [])[:4])]

    # 4. Prepend single new micro-lesson and retain latest 5
    lessons = [dict(l) for l in (existing.get("dailyMicroLessons") or [])]
    new_lesson = validate_micro_lesson(delta.get("newMicroLesson"), date_slug)
    if new_lesson:
        lessons = [new_lesson] + [l for l in lessons if l.get("title") != new_lesson["title"]]
    lessons = lessons[:MAX_MICRO_LESSONS]

    return {
        "updatedAt": now_str,
        "seasonTheme": clean_str(str(delta.get("seasonTheme") or existing.get("seasonTheme") or "")),
        "dailyDigest": clean_str(str(delta.get("dailyDigest") or existing.get("dailyDigest") or "")),
        "exchangeRates": fx_rates,
        "activeSeasonPeaks": _format_slim_peaks(active_peaks),
        "selectionMethod": SELECTION_METHOD,
        "radarHighlights": radar,
        "dailyMicroLessons": lessons,
        "products": validated_products,
    }


def update_archive(payload: dict[str, Any], archive_dir: Path = ARCHIVE_DIR, max_days: int = MAX_ARCHIVE_DAYS) -> dict[str, Any]:
    """Save `YYYY-MM-DD.json` snapshot and regenerate `archive/index.json` (retaining latest 30 days)."""
    archive_dir.mkdir(parents=True, exist_ok=True)
    date_str = str(payload.get("updatedAt", ""))[:10]
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", date_str):
        date_str = datetime.now(CN_TZ).strftime("%Y-%m-%d")

    snap_path = archive_dir / f"{date_str}.json"
    snap_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    dated_files = sorted(
        (p for p in archive_dir.glob("*.json") if re.match(r"^\d{4}-\d{2}-\d{2}\.json$", p.name)),
        key=lambda p: p.stem,
        reverse=True,
    )
    for stale in dated_files[max_days:]:
        stale.unlink(missing_ok=True)
    kept_files = dated_files[:max_days]

    latest_date = kept_files[0].stem if kept_files else date_str
    entries: list[dict[str, Any]] = []
    for f in kept_files:
        d = f.stem
        try:
            snap = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        entries.append({
            "date": d,
            "label": f"{d}（今日）" if d == latest_date else d,
            "seasonTheme": snap.get("seasonTheme", ""),
            "productCount": len(snap.get("products", [])),
            "file": f"./data/archive/{d}.json",
        })

    index_payload = {"latestDate": latest_date, "entries": entries}
    (archive_dir / "index.json").write_text(
        json.dumps(index_payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"Archive updated: {snap_path.name} + index.json ({len(entries)} days retained)")
    return index_payload


def sync_public_to_docs() -> dict[str, int]:
    """Mirror `public/data/` and `public/images/products/` directly to `docs/` (zero npm run build!)."""
    data_copied = 0
    img_copied = 0

    DOCS_DATA_DIR.mkdir(parents=True, exist_ok=True)
    docs_archive = DOCS_DATA_DIR / "archive"
    if docs_archive.exists():
        shutil.rmtree(docs_archive)

    for src in PUBLIC_DATA_DIR.rglob("*"):
        if not src.is_file() or src.name == "trends.prev.json":
            continue
        rel = src.relative_to(PUBLIC_DATA_DIR)
        dst = DOCS_DATA_DIR / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        data_copied += 1

    if PUBLIC_IMG_DIR.exists():
        DOCS_IMG_DIR.mkdir(parents=True, exist_ok=True)
        for src in PUBLIC_IMG_DIR.iterdir():
            if not src.is_file():
                continue
            dst = DOCS_IMG_DIR / src.name
            if not dst.exists() or dst.stat().st_size != src.stat().st_size or int(src.stat().st_mtime) > int(dst.stat().st_mtime):
                shutil.copy2(src, dst)
                img_copied += 1

    print(f"Zero-rebuild mirror -> docs/: {data_copied} data files, {img_copied} updated images")
    return {"dataFiles": data_copied, "imagesCopied": img_copied}


def load_compact_signals() -> str:
    if COMPACT_SIGNALS_PATH.exists():
        return COMPACT_SIGNALS_PATH.read_text(encoding="utf-8")
    if RAW_SIGNALS_PATH.exists():
        return write_compact_from_raw(RAW_SIGNALS_PATH, COMPACT_SIGNALS_PATH)
    raise SystemExit("Neither scripts/signals_compact.txt nor scripts/raw_signals.json found.")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="gemini-helium-xhigh")
    parser.add_argument("--signals-only", action="store_true", help="Refresh FX, timestamp, and archive without calling Helium")
    parser.add_argument("--rescore-only", action="store_true", help="Deterministically score all existing products (0 LLM tokens)")
    parser.add_argument("--probe-all", action="store_true", help="Probe 1688 supply for all uncached products instead of capping at 6")
    parser.add_argument("--dry-run-delta", type=str, help="Merge a local delta JSON file to verify the pipeline without calling Helium")
    parser.add_argument("--print-prompt", action="store_true", help="Print the Delta prompt and token estimate without invoking Helium")
    parser.add_argument("--sync-docs", action="store_true", help="Also mirror public/data and public/images/products to docs/")
    args = parser.parse_args()

    existing = (
        json.loads(TRENDS_PATH.read_text(encoding="utf-8"))
        if TRENDS_PATH.exists()
        else {"products": [], "seasonTheme": "", "dailyDigest": "", "radarHighlights": [], "dailyMicroLessons": []}
    )
    raw_signals = json.loads(RAW_SIGNALS_PATH.read_text(encoding="utf-8")) if RAW_SIGNALS_PATH.exists() else {}
    now_str = raw_signals.get("collectedAt") or existing.get("updatedAt") or datetime.now(CN_TZ).strftime("%Y-%m-%d %H:%M")
    fx_rates = raw_signals.get("exchangeRates") or existing.get("exchangeRates") or {}
    probe_budget = max(len(existing.get("products", [])), 24) if args.probe_all else 6

    if args.print_prompt:
        compact = load_compact_signals()
        prompt = build_delta_prompt(compact, existing, raw_signals)
        print(prompt)
        print(f"\n--- stats: {len(prompt.encode('utf-8'))} bytes (~{estimate_tokens(prompt)} tokens) ---")
        return

    if args.rescore_only:
        base_payload = dict(existing)
        if fx_rates:
            base_payload["exchangeRates"] = fx_rates
        updated, stats = rescore_all_products(base_payload, raw_signals, max_new_probes=probe_budget, delay=1.1)
        print(
            f"Rescored {stats['total']} products | probes={stats['newProbes']} cacheHits={stats['cacheHits']} "
            f"probeOk={stats['probeOk']} offerMatches={stats['offerCountMatches']} | "
            f"score range {stats['minScore']}-{stats['maxScore']} (avg {stats['avgScore']})"
        )
        now_str = str(updated.get("updatedAt") or now_str)
    elif args.signals_only:
        active_peaks = _resolve_active_peaks(raw_signals, now_str)
        updated = {
            **existing,
            "updatedAt": now_str,
            "exchangeRates": fx_rates,
            "activeSeasonPeaks": _format_slim_peaks(active_peaks),
            "selectionMethod": SELECTION_METHOD,
        }
    elif args.dry_run_delta:
        delta = json.loads(Path(args.dry_run_delta).read_text(encoding="utf-8"))
        updated = merge_delta(existing, delta, now_str, fx_rates, raw_signals, max_new_probes=probe_budget)
    else:
        compact = load_compact_signals()
        prompt = build_delta_prompt(compact, existing, raw_signals)
        delta, _ = call_helium(prompt, args.model)
        updated = merge_delta(existing, delta, now_str, fx_rates, raw_signals, max_new_probes=probe_budget)

    if TRENDS_PATH.exists():
        shutil.copy2(TRENDS_PATH, BACKUP_PATH)

    TRENDS_PATH.parent.mkdir(parents=True, exist_ok=True)
    TRENDS_PATH.write_text(json.dumps(updated, ensure_ascii=False, indent=2), encoding="utf-8")
    update_archive(updated)
    print(f"Updated {TRENDS_PATH} ({len(updated['products'])} products) at {now_str}")

    if args.sync_docs:
        sync_public_to_docs()


if __name__ == "__main__":
    main()
