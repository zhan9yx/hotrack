#!/usr/bin/env python3
"""
Use local Gemini Helium (XHigh) via `agy -p --model gemini-helium-xhigh` to turn
freshly collected domestic Chinese signals (`scripts/raw_signals.json`) into
parent-friendly, zero-English-barrier product picks in `public/data/trends.json`.

Safeguards:
- Strictly validates the returned JSON schema before touching `public/data/trends.json`.
- Always strips em-dashes / spaced en-dashes for clean Chinese editorial copy.
- Backs up previous `trends.json` to `trends.prev.json`.
- Supports `--signals-only` mode to refresh channel snapshots without re-generating products.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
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
VALID_ART = {
    "kitchen",
    "storage",
    "warmth",
    "festival",
    "craft",
    "desk",
    "pet",
    "baby",
    "beauty",
    "gadget",
    "bag",
    "home_general",
}


def clean_str(val: str) -> str:
    return val.replace("——", "，").replace("—", "，").replace(" – ", "，").strip()


def validate_product(item: dict) -> dict:
    required_str = ["id", "name", "subCategory", "reason", "inspectionTip", "pitfallTip"]
    for key in required_str:
        if not isinstance(item.get(key), str) or not item[key].strip():
            raise ValueError(f"Missing/empty string field: {key}")
        item[key] = clean_str(item[key])

    if item.get("category") not in VALID_CATEGORIES:
        raise ValueError(f"Invalid category: {item.get('category')}")
    if item.get("platform") not in VALID_PLATFORMS:
        item["platform"] = "both"
    if item.get("trendStage") not in VALID_STAGES:
        item["trendStage"] = "hot"
    if item.get("illustration") not in VALID_ART:
        item["illustration"] = "home_general"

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
        "titleEn": clean_str(str(sp["titleEn"])),
        "titleZhExplain": clean_str(str(sp["titleZhExplain"])),
        "bullets": [
            {"en": clean_str(str(b["en"])), "zh": clean_str(str(b["zh"]))}
            for b in sp["bullets"][:3]
        ],
    }
    return item


def build_helium_prompt(raw_signals: dict, existing_products: list[dict]) -> str:
    today = datetime.now(CN_TZ).strftime("%Y年%m月%d日")
    signal_summary = "\n".join(
        f"- {c['channel']}：{'、'.join(c['keywords'][:10])}"
        for c in raw_signals.get("channels", [])
    )
    prev_names = "、".join(p["name"] for p in existing_products[:15])
    return f"""你是「好货风向标」的每日选品编辑，服务对象是年纪较大、不大会用电脑、零英语基础、正在学开小红书和虾皮（Shopee）网店的父母。
今天是 {today}（北京时间）。

以下是刚刚从国内 6 个公开渠道实时抓取到的热点与买家搜索信号：
{signal_summary}

上一期已推荐商品：{prev_names}

请结合今天的真实季节、节假日节奏与上述国内热点信号，更新产出 15 款应季、新手好上手、支持一件代发的精选好货：
- 类别必须均衡：home（家居厨卫与应季百货）5 款，xiaohongshu（小红书高互动轻巧好物）5 款，shopee（虾皮东南亚轻小件，须纯普货无液体无电池）5 款。
- 保留表现依然强劲的当季常青款，并根据今日新趋势替换或微调至少 2-4 款新机会或热度数值。
- 所有中文说明必须用菜市场/过日子式大白话，绝不使用长破折号（—）。
- 虾皮双语包必须为英文标题附带中文逐词解释，并为每条英文卖点附带中文对照。

请只输出一个合法 JSON 对象（不要任何 Markdown 以外的解释文字），严格符合以下结构：
{{
  "seasonTheme": "当前季节与节令选品主题（20字以内）",
  "dailyDigest": "2句温暖大白话今日导读（80-120字）",
  "products": [
    {{
      "id": "home-1",
      "name": "商品中文名",
      "category": "home | xiaohongshu | shopee",
      "subCategory": "简短二级分类",
      "illustration": "kitchen | storage | warmth | festival | craft | desk | pet | baby | beauty | gadget | bag | home_general",
      "platform": "xiaohongshu | shopee | both",
      "rating": 5,
      "heatScore": 92,
      "trendStage": "rising | hot | early",
      "sourceChannels": ["渠道1", "渠道2"],
      "reason": "2-3句大白话推荐理由",
      "costMin": 4.0,
      "costMax": 8.0,
      "suggestedPrice": 24.9,
      "profitMin": 12.0,
      "profitMax": 20.0,
      "marginPercent": 68,
      "weightGrams": 120,
      "dropshipFriendly": true,
      "sourcingKeywords": ["1688精准搜索词1", "搜索词2", "搜索词3"],
      "inspectionTip": "1句挑货验货要点",
      "pitfallTip": "1-2句避坑提醒",
      "xhsTemplate": {{
        "title": "小红书标题",
        "points": ["实拍卖点1", "实拍卖点2", "实拍卖点3"],
        "hashtags": ["#标签1", "#标签2", "#标签3", "#标签4", "#标签5"]
      }},
      "shopeeTemplate": {{
        "targetMarkets": ["中国台湾", "马来西亚", "新加坡"],
        "titleEn": "English SEO title",
        "titleZhExplain": "整句与关键词大白话中文解释",
        "bullets": [
          {{"en": "Bullet 1 in English", "zh": "中文对照1"}},
          {{"en": "Bullet 2 in English", "zh": "中文对照2"}},
          {{"en": "Bullet 3 in English", "zh": "中文对照3"}}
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
    parser.add_argument(
        "--signals-only",
        action="store_true",
        help="Only refresh channel hotwords and timestamp without invoking Helium",
    )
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

    if args.signals_only:
        updated = {
            **existing,
            "updatedAt": now_str,
            "channels": raw_signals["channels"],
        }
    else:
        prompt = build_helium_prompt(raw_signals, existing.get("products", []))
        ai_result = call_helium(prompt, args.model)
        raw_products = ai_result.get("products", [])
        if len(raw_products) < 9:
            raise ValueError(f"Expected >= 9 products from Helium, got {len(raw_products)}")
        validated = [validate_product(p) for p in raw_products[:15]]
        updated = {
            "updatedAt": now_str,
            "seasonTheme": clean_str(str(ai_result.get("seasonTheme") or existing.get("seasonTheme"))),
            "dailyDigest": clean_str(str(ai_result.get("dailyDigest") or existing.get("dailyDigest"))),
            "collectorModel": f"Gemini Helium ({args.model})",
            "channels": raw_signals["channels"],
            "products": validated,
        }

    if TRENDS_PATH.exists():
        shutil.copy2(TRENDS_PATH, BACKUP_PATH)

    TRENDS_PATH.parent.mkdir(parents=True, exist_ok=True)
    TRENDS_PATH.write_text(json.dumps(updated, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"Updated {TRENDS_PATH} ({len(updated['products'])} products, "
        f"{len(updated['channels'])} live channels) at {now_str}"
    )


if __name__ == "__main__":
    main()
