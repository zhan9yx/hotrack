#!/usr/bin/env python3
"""
Use local Gemini Helium (XHigh) via `agy --model gemini-helium-xhigh --print ...`
to synthesize freshly collected domestic + overseas community signals (`scripts/raw_signals.json`)
into parent-friendly product picks, consumer-only trend radar highlights, live FX rates,
and daily 3-minute micro-lessons inside `public/data/trends.json`.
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
TRENDS_PATH = ROOT / "public" / "data" / "trends.json"
BACKUP_PATH = ROOT / "public" / "data" / "trends.prev.json"

CN_TZ = timezone(timedelta(hours=8))
VALID_CATEGORIES = {"home", "xiaohongshu", "shopee"}
VALID_PLATFORMS = {"xiaohongshu", "shopee", "both"}
VALID_STAGES = {"rising", "hot", "early"}


def clean_str(val: str) -> str:
    return val.replace("——", "，").replace("—", "，").replace(" – ", "，").strip()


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

    item["dropshipFriendly"] = bool(item.get("dropshipFriendly", True))
    item["sourceChannels"] = [clean_str(str(x)) for x in item.get("sourceChannels", [])][:3]
    item["sourcingKeywords"] = [clean_str(str(x)) for x in item.get("sourcingKeywords", [])][:3]
    if not item["sourcingKeywords"]:
        raise ValueError("Missing sourcingKeywords")

    xhs = item.get("xhsTemplate") or {}
    item["xhsTemplate"] = {
        "title": clean_str(str(xhs["title"])),
        "points": [clean_str(str(p)) for p in xhs["points"][:3]],
        "hashtags": [str(h).strip() for h in xhs["hashtags"][:5]],
    }

    sp = item.get("shopeeTemplate") or {}
    item["shopeeTemplate"] = {
        "targetMarkets": [clean_str(str(m)) for m in sp.get("targetMarkets", ["中国台湾", "马来西亚"])],
        "titleTw": clean_str(str(sp["titleTw"])) if sp.get("titleTw") else None,
        "titleEn": clean_str(str(sp["titleEn"])),
        "titleZhExplain": clean_str(str(sp["titleZhExplain"])),
        "bullets": [
            {"en": clean_str(str(b["en"])), "zh": clean_str(str(b["zh"]))}
            for b in sp["bullets"][:3]
        ],
    }
    return item


def build_helium_prompt(raw_signals: dict, existing: dict) -> str:
    today = datetime.now(CN_TZ).strftime("%Y年%m月%d日")
    signal_summary = "\n".join(
        f"- [{c.get('region', 'domestic')}] {c['channel']}：{'、'.join(c['keywords'][:10])}"
        for c in raw_signals.get("channels", [])
    )
    prev_names = "、".join(p["name"] for p in existing.get("products", [])[:15])
    return f"""你是「好货风向标」的每日选品与学堂主编，服务使用全中文界面开展小红书与虾皮（Shopee）网店选品、测算和运营的独立店主。
行文风格要求：平等、干练、清晰、通俗实用，把读者当作成熟理性的独立创业者与店主；严禁在页面文案中出现“爸妈”“老人”“中老年”“问孩子”“别慌”等带年龄标签、居高临下或同情口吻的措辞。
今天是 {today}（北京时间）。

以下是刚刚从国内平台、国内社区论坛（少数派/V2EX/豆瓣）以及海外社区论坛（Reddit、X 东南亚与全球趋势、东南亚 Google 热搜、Product Hunt）实采的原始热词：
{signal_summary}

上一期推荐商品：{prev_names}

请完成以下三项整理，并**只输出一个合法 JSON 对象**（不含多余解释，中文严禁使用长破折号 —）：
1. 过滤掉所有无关的娱乐八卦、体育赛事与时政新闻，提炼 4 条「海内外消费风向摘要」(`radarHighlights`，国内 2 条 + 海外 Reddit/X/东南亚 2 条)，每条只讲能指导卖货的消费动向。
2. 更新产出 15 款应季、轻巧、支持一件代发的新手精选好货（`home` 5 款、`xiaohongshu` 5 款、`shopee` 5 款纯普货无液体无电池）。保留当季稳健爆款并结合今日热词微调 2-4 款，若原商品保留请沿用原 `id` 以保留实拍图，每款须带 `overseasBuzz`（如有海外社区或东南亚趋势则用一句大白话说明）、小红书模板与虾皮双语包（附台湾繁体标题 `titleTw` 与英文逐词中文解释）。
3. 更新 5 篇应季「每日 3 分钟微课」(`dailyMicroLessons`)，结合今天日期与最新平台规则/实操技巧，每篇 3 条大白话干货 + 1 件今天能做的小事。

JSON 格式：
{{
  "seasonTheme": "20字以内当季主题",
  "dailyDigest": "2句温暖大白话导读（80-110字）",
  "radarHighlights": [
    {{
      "id": "radar-1",
      "region": "domestic | global",
      "sourceName": "来源渠道概括（如 海外论坛 · Reddit 耐用好物与虾皮社区）",
      "categoryLabel": "一句话消费风向标题",
      "summary": "2句大白话消费解读",
      "hotKeywords": ["消费词1", "消费词2", "消费词3", "消费词4"]
    }}
  ],
  "dailyMicroLessons": [
    {{
      "id": "micro-1",
      "title": "15字以内标题",
      "stage": "刚起步 | 准备上架 | 正在出单 | 防坑必看",
      "readTime": "2 分钟",
      "points": ["干货1", "干货2", "干货3"],
      "todayAction": "今天能做的一件小事"
    }}
  ],
  "products": [
    {{
      "id": "home-1",
      "name": "商品中文名",
      "image": "./images/products/home-1.jpg",
      "category": "home | xiaohongshu | shopee",
      "subCategory": "二级分类",
      "platform": "xiaohongshu | shopee | both",
      "rating": 5,
      "heatScore": 92,
      "trendStage": "rising | hot | early",
      "sourceChannels": ["渠道1", "渠道2"],
      "overseasBuzz": "一句海外社区/东南亚趋势观察",
      "reason": "2-3句大白话推荐理由",
      "costMin": 4.0,
      "costMax": 8.0,
      "suggestedPrice": 24.9,
      "profitMin": 12.0,
      "profitMax": 18.0,
      "marginPercent": 65,
      "weightGrams": 120,
      "dropshipFriendly": true,
      "sourcingKeywords": ["1688关键词1", "关键词2", "关键词3"],
      "inspectionTip": "验货要点",
      "pitfallTip": "避坑提醒",
      "xhsTemplate": {{
        "title": "小红书标题",
        "points": ["卖点1", "卖点2", "卖点3"],
        "hashtags": ["#标签1", "#标签2", "#标签3", "#标签4", "#标签5"]
      }},
      "shopeeTemplate": {{
        "targetMarkets": ["中国台湾", "马来西亚", "新加坡"],
        "titleTw": "台灣站繁體標題",
        "titleEn": "English SEO title",
        "titleZhExplain": "英文标题大白话中文对照",
        "bullets": [
          {{"en": "Bullet 1", "zh": "中文1"}},
          {{"en": "Bullet 2", "zh": "中文2"}},
          {{"en": "Bullet 3", "zh": "中文3"}}
        ]
      }}
    }}
  ]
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


def call_helium(prompt: str, model: str) -> dict:
    agy_bin = shutil.which("agy") or str(Path.home() / ".local" / "bin" / "agy")
    cmd = [
        agy_bin,
        "--model",
        model,
        "--output-format",
        "text",
        "--disable-slash-commands",
        "--print-timeout",
        "240s",
        "--print",
        prompt,
    ]
    print(f"Invoking Helium ({model}) via agy CLI...")
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=260)
    if proc.returncode != 0:
        raise RuntimeError(f"agy exited with {proc.returncode}: {proc.stderr[:400]}")
    return extract_json_object(proc.stdout)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="gemini-helium-xhigh")
    parser.add_argument("--signals-only", action="store_true")
    args = parser.parse_args()

    if not RAW_SIGNALS_PATH.exists():
        raise SystemExit("scripts/raw_signals.json not found. Run collect_signals.py first.")

    raw_signals = json.loads(RAW_SIGNALS_PATH.read_text(encoding="utf-8"))
    existing = (
        json.loads(TRENDS_PATH.read_text(encoding="utf-8"))
        if TRENDS_PATH.exists()
        else {"products": [], "seasonTheme": "", "dailyDigest": ""}
    )
    now_str = raw_signals.get("collectedAt") or datetime.now(CN_TZ).strftime("%Y-%m-%d %H:%M")
    fx_rates = raw_signals.get("exchangeRates") or existing.get("exchangeRates")

    if args.signals_only:
        updated = {
            **existing,
            "updatedAt": now_str,
            "exchangeRates": fx_rates,
        }
    else:
        prompt = build_helium_prompt(raw_signals, existing)
        ai_result = call_helium(prompt, args.model)
        raw_products = ai_result.get("products", [])
        if len(raw_products) < 9:
            raise ValueError(f"Expected >= 9 products, got {len(raw_products)}")
        validated = [validate_product(p) for p in raw_products[:15]]

        radar = ai_result.get("radarHighlights") or existing.get("radarHighlights") or []
        lessons = ai_result.get("dailyMicroLessons") or existing.get("dailyMicroLessons") or []

        updated = {
            "updatedAt": now_str,
            "seasonTheme": clean_str(str(ai_result.get("seasonTheme") or existing.get("seasonTheme"))),
            "dailyDigest": clean_str(str(ai_result.get("dailyDigest") or existing.get("dailyDigest"))),
            "exchangeRates": fx_rates,
            "radarHighlights": radar[:4],
            "dailyMicroLessons": lessons[:5],
            "products": validated,
        }

    if TRENDS_PATH.exists():
        shutil.copy2(TRENDS_PATH, BACKUP_PATH)

    TRENDS_PATH.parent.mkdir(parents=True, exist_ok=True)
    TRENDS_PATH.write_text(json.dumps(updated, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Updated {TRENDS_PATH} ({len(updated['products'])} products) at {now_str}")


if __name__ == "__main__":
    main()
