#!/usr/bin/env python3
"""
High-efficiency Delta enrichment engine for 好货风向标.

Instead of rewriting all 24 full product objects every evening (~12-14k output tokens),
this script feeds ONLY:
  1) `scripts/signals_compact.txt` (<= 1.5 KB filtered e-commerce digest with URLs)
  2) A compact 24-line roster (`id | name | category | heatScore`, ~600 chars)
  3) Existing micro-lesson titles (~120 chars)

Helium returns a lightweight Delta JSON (~2-3k output tokens, >75% token reduction):
  - seasonTheme, dailyDigest, 4 radarHighlights (with sourceLinks)
  - heatUpdates: { "<id>": <int> }
  - replaceProducts: 3-6 new/refreshed full product objects
  - newMicroLesson: 1 fresh daily 3-minute micro-lesson

Python then deterministically:
  - Validates & merges into 24 products (8 home / 8 xiaohongshu / 8 shopee)
  - Prepends the new micro-lesson (keeping latest 5)
  - Writes `public/data/trends.json` (backing up `trends.prev.json`)
  - Saves daily archive snapshot `public/data/archive/YYYY-MM-DD.json`
  - Rebuilds `public/data/archive/index.json` (latest 30 days)
  - Provides `sync_public_to_docs()` to mirror data/images directly with zero `npm run build`
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_SIGNALS_PATH = ROOT / "scripts" / "raw_signals.json"
COMPACT_SIGNALS_PATH = ROOT / "scripts" / "signals_compact.txt"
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
    ("义乌", {"label": "义乌购榜单", "url": "https://www.yiwugo.com/"}),
    ("1688", {"label": "1688货源", "url": "https://www.1688.com/"}),
    ("抖音", {"label": "抖音热榜", "url": "https://www.douyin.com/hot"}),
    ("百度", {"label": "百度民生", "url": "https://top.baidu.com/board?tab=livelihood"}),
    ("头条", {"label": "今日头条", "url": "https://www.toutiao.com/"}),
    ("腾讯", {"label": "腾讯新闻", "url": "https://news.qq.com/"}),
    ("B站", {"label": "B站热门", "url": "https://www.bilibili.com/v/popular/all"}),
    ("少数派", {"label": "少数派", "url": "https://sspai.com/"}),
    ("豆瓣", {"label": "豆瓣小组", "url": "https://www.douban.com/group/"}),
    ("V2EX", {"label": "V2EX热议", "url": "https://www.v2ex.com/?tab=hot"}),
    ("BuyItForLife", {"label": "Reddit好物", "url": "https://www.reddit.com/r/BuyItForLife/"}),
    ("organization", {"label": "Reddit收纳", "url": "https://www.reddit.com/r/organization/"}),
    ("CleaningTips", {"label": "Reddit清洁", "url": "https://www.reddit.com/r/CleaningTips/"}),
    ("AsianBeauty", {"label": "Reddit美妆", "url": "https://www.reddit.com/r/AsianBeauty/"}),
    ("Shopee", {"label": "Reddit虾皮", "url": "https://www.reddit.com/r/ShopeePH/"}),
    ("虾皮", {"label": "Reddit虾皮", "url": "https://www.reddit.com/r/ShopeePH/"}),
    ("Reddit", {"label": "Reddit好物", "url": "https://www.reddit.com/r/BuyItForLife/"}),
    ("马来", {"label": "马来X趋势", "url": "https://trends24.in/malaysia/"}),
    ("新加坡", {"label": "新加坡X趋势", "url": "https://trends24.in/singapore/"}),
    ("X ", {"label": "马来X趋势", "url": "https://trends24.in/malaysia/"}),
    ("台湾", {"label": "台湾热搜", "url": "https://trends.google.com/trending?geo=TW"}),
    ("Product Hunt", {"label": "新品灵感榜", "url": "https://www.producthunt.com/"}),
]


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


def sanitize_copy_drafts(raw_drafts, pid: str = "") -> dict | None:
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
        out.append({"label": "义乌购榜单", "url": "https://www.yiwugo.com/"})
    return out


def validate_source_links(raw_links, fallback_channels: list[str], max_links: int = 4) -> list[dict]:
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


def validate_micro_lesson(item: dict, date_slug: str) -> dict | None:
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


def build_compact_roster(products: list[dict]) -> str:
    """Only id | name | category | heatScore (~600 chars for 24 items)."""
    return "\n".join(
        f"{p['id']} | {p['name']} | {p['category']} | {p['heatScore']}"
        for p in products
    )


def build_delta_prompt(compact_signals: str, existing: dict) -> str:
    today = datetime.now(CN_TZ).strftime("%Y年%m月%d日")
    roster = build_compact_roster(existing.get("products", []))
    prev_lessons = " / ".join(
        l.get("title", "") for l in existing.get("dailyMicroLessons", [])[:5]
    )
    return f"""你是「好货风向标」每日选品主编（增量更新模式）。读者是独立店主，口吻必须平等、干练、通俗实用；严禁出现“爸妈/老人/中老年/孩子/别慌”等词，严禁使用长破折号 —。
今天：{today}（北京时间）。

今日压缩热词（已去噪，含真实来源 URL）：
{compact_signals.strip()}

现有 24 款选品清单（id | 名称 | 分类 | 热度）：
{roster}

近期微课标题（避免重复）：{prev_lessons}

请**仅输出一个合法增量 JSON 对象**（不要重写未变动的商品，以节省输出 Token）：
1. `seasonTheme`（<=20字）、`dailyDigest`（2句干练导读，80-110字）。
2. `radarHighlights`（4 条：2 条 domestic + 2 条 global，仅提炼消费选品动向，每条带 `sourceLinks`: 2-3 个真实 `https://` 链接，`label` 精简 2-8 字）。
3. `heatUpdates`: 字典，仅更新保留商品的新热度（60-99 整数）。
4. `replaceProducts`: 仅输出 **3-6 款**当天新冒头的潜力轻小件（`home`/`xiaohongshu`/`shopee` 纯普货无液体无电池，沿用被替换槽位 `id` 保持每类 8 款），每款包含完整字段（含 `sourceLinks` 1-2 个、`overseasBuzz`、台湾繁体 `titleTw`、`titleEn` 与逐词中文解释 `titleZhExplain` 及去 AI 味 `copyDrafts`）。
5. `newMicroLesson`: 仅新增 **1 篇**今日 3 分钟微课（3 条实用干货 + 1 件今天能做的小事）。

`copyDrafts` 写作规范（遵循 `.agents/skills/hotrack-copywriting/SKILL.md`）：
- 口语短句 8-22 字，禁 AI 套话/感叹号滥用/破折号/年龄说教词（爸妈/父母/老人/中老年/孩子/子女/阿姨/叔叔/别慌/捂紧钱包）。
- 禁网感夸张词与广告法极限词（绝绝子/yyds/救命/用到爽/都很绝/太乖了/太治愈/神器/万能/第一/最好/绝对/100%/永久/根治等）。
- `xhsHooks.unbox`/`pain` 各 40-70 字写具体手感与痛点动作；`caveat` 18-38 字写给买家的诚实边界/保养提醒（非卖家避坑）。
- `twNote` 用地道台湾繁体（矽膠/流理台/氣炸鍋/紅包袋/魔鬼氈/滑鼠/品質/出貨/聊聊），禁假「台灣現貨」，提跨境 5-10 天或规格要点。
- `seaNote` 15-28 词自然简短英语（禁 Hi dear/Dear valued customer/rest assured），配 `seaNoteZh` 大白话中文。

JSON 结构：
{{
  "seasonTheme": "...",
  "dailyDigest": "...",
  "radarHighlights": [
    {{
      "id": "radar-domestic-ec",
      "region": "domestic",
      "sourceName": "国内电商与短视频",
      "categoryLabel": "...",
      "summary": "...",
      "hotKeywords": ["词1","词2","词3","词4"],
      "sourceLinks": [{{"label":"淘宝热搜","url":"https://www.taobao.com/"}},{{"label":"抖音热榜","url":"https://www.douyin.com/hot"}}]
    }}
  ],
  "heatUpdates": {{"home-1": 86, "shopee-5": 97}},
  "replaceProducts": [
    {{
      "id": "home-6",
      "name": "商品名",
      "image": "./images/products/home-6.jpg",
      "category": "home",
      "subCategory": "二级分类",
      "platform": "both",
      "rating": 5,
      "heatScore": 91,
      "trendStage": "rising",
      "sourceChannels": ["淘宝热搜","Reddit收纳"],
      "sourceLinks": [{{"label":"淘宝热搜","url":"https://www.taobao.com/"}},{{"label":"Reddit收纳","url":"https://www.reddit.com/r/organization/"}}],
      "overseasBuzz": "一句海外趋势观察",
      "reason": "2-3句推荐理由",
      "costMin": 4.5, "costMax": 8.0, "suggestedPrice": 24.9,
      "profitMin": 12.0, "profitMax": 16.5, "marginPercent": 57,
      "weightGrams": 150, "dropshipFriendly": true,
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


def merge_delta(existing: dict, delta: dict, now_str: str, fx_rates: dict) -> dict:
    date_slug = now_str[:10].replace("-", "")
    products = [dict(p) for p in existing.get("products", [])]
    by_id = {p["id"]: i for i, p in enumerate(products)}

    # 1. Apply heat updates to existing products
    heat_updates = delta.get("heatUpdates") or {}
    if isinstance(heat_updates, dict):
        for pid, score in heat_updates.items():
            if pid in by_id:
                try:
                    products[by_id[pid]]["heatScore"] = max(60, min(99, int(round(float(score)))))
                except (TypeError, ValueError):
                    pass

    # 2. Apply 3-6 replacement/new products while preserving 8/8/8 category balance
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

        if pid in by_id and products[by_id[pid]]["category"] == cat:
            idx = by_id[pid]
            new_p["image"] = f"./images/products/{pid}.jpg"
            products[idx] = new_p
            replaced_ids.add(pid)
        elif cat_count < TARGET_PER_CATEGORY:
            # Avoid id collisions across categories
            if pid in by_id:
                pid = f"{cat}-{cat_count + 1}"
                new_p["id"] = pid
            new_p["image"] = f"./images/products/{pid}.jpg"
            products.append(new_p)
            by_id[pid] = len(products) - 1
            replaced_ids.add(pid)
        else:
            # Replace the lowest-heat untouched product in the target category
            candidates = [
                (i, p) for i, p in enumerate(products)
                if p["category"] == cat and p["id"] not in replaced_ids
            ]
            if not candidates:
                continue
            target_idx, target_p = min(candidates, key=lambda x: x[1].get("heatScore", 0))
            slot_id = target_p["id"]
            new_p["id"] = slot_id
            new_p["image"] = f"./images/products/{slot_id}.jpg"
            by_id.pop(slot_id, None)
            products[target_idx] = new_p
            by_id[slot_id] = target_idx
            replaced_ids.add(slot_id)

    # Validate existing products too (ensuring sourceLinks & titleTw)
    validated_products = [validate_product(p) for p in products]

    # Sort neatly by category order (home -> xiaohongshu -> shopee) then slot id
    cat_rank = {"home": 0, "xiaohongshu": 1, "shopee": 2}
    def _sort_key(p: dict) -> tuple[int, int, str]:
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
        "radarHighlights": radar,
        "dailyMicroLessons": lessons,
        "products": validated_products,
    }


def update_archive(payload: dict, archive_dir: Path = ARCHIVE_DIR, max_days: int = MAX_ARCHIVE_DAYS) -> dict:
    """Save `YYYY-MM-DD.json` snapshot and regenerate `archive/index.json` (retaining latest 30 days)."""
    archive_dir.mkdir(parents=True, exist_ok=True)
    date_str = str(payload.get("updatedAt", ""))[:10]
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", date_str):
        date_str = datetime.now(CN_TZ).strftime("%Y-%m-%d")

    snap_path = archive_dir / f"{date_str}.json"
    snap_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    # Collect all YYYY-MM-DD.json archives
    dated_files = sorted(
        (p for p in archive_dir.glob("*.json") if re.match(r"^\d{4}-\d{2}-\d{2}\.json$", p.name)),
        key=lambda p: p.stem,
        reverse=True,
    )

    # Prune beyond max_days
    for stale in dated_files[max_days:]:
        stale.unlink(missing_ok=True)
    kept_files = dated_files[:max_days]

    latest_date = kept_files[0].stem if kept_files else date_str
    entries: list[dict] = []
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

    # Sync data directory cleanly (excluding trends.prev.json)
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

    # Sync product images cleanly (copy only new/changed files)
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
        from collect_signals import write_compact_from_raw
        return write_compact_from_raw(RAW_SIGNALS_PATH, COMPACT_SIGNALS_PATH)
    raise SystemExit("Neither scripts/signals_compact.txt nor scripts/raw_signals.json found.")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="gemini-helium-xhigh")
    parser.add_argument("--signals-only", action="store_true", help="Refresh FX, timestamp, and archive without calling Helium")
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
    now_str = raw_signals.get("collectedAt") or datetime.now(CN_TZ).strftime("%Y-%m-%d %H:%M")
    fx_rates = raw_signals.get("exchangeRates") or existing.get("exchangeRates") or {}

    if args.print_prompt:
        compact = load_compact_signals()
        prompt = build_delta_prompt(compact, existing)
        print(prompt)
        print(f"\n--- stats: {len(prompt.encode('utf-8'))} bytes (~{estimate_tokens(prompt)} tokens) ---")
        return

    if args.signals_only:
        updated = {
            **existing,
            "updatedAt": now_str,
            "exchangeRates": fx_rates,
        }
    elif args.dry_run_delta:
        delta = json.loads(Path(args.dry_run_delta).read_text(encoding="utf-8"))
        updated = merge_delta(existing, delta, now_str, fx_rates)
    else:
        compact = load_compact_signals()
        prompt = build_delta_prompt(compact, existing)
        delta, _ = call_helium(prompt, args.model)
        updated = merge_delta(existing, delta, now_str, fx_rates)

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
