#!/usr/bin/env python3
"""
Zero-token real product photograph fetcher for 好货风向标 (hotrack).

Strictly NO AI image generation. Fetches genuine e-commerce / web product photos
using public, zero-login endpoints in priority order:
  1. 1688 货源聚合页 (`https://www.1688.com/chanpin/-<GBK_HEX>.html`)
     Parses official schema.org JSON-LD (`ItemList` -> `Product`) directly from SSR HTML.
     Returns authentic 800x800 `cbu01.alicdn.com/img/ibank/` product images plus
     traceable `detail.1688.com/offer/<id>.html` source URLs.
  2. 360 图片 (`https://image.so.com/j`) fallback (must still pass subject gate).
  3. Bing CN 图片 (`https://cn.bing.com/images/async`) fallback (must still pass subject gate).

Safety guarantees (Photo-Guard):
  - Archive isolation: DEFAULT processes ONLY `public/data/trends.json`. Historical
    `public/data/archive/*.json` files are immutable snapshots and are NEVER mutated.
    When `--include-archive` is explicitly passed, archive images are written to
    `public/images/archive/{date}/{pid}.jpg`, never `public/images/products/`.
  - Overlapping Chinese 2-gram & 3-gram tokenization with tail-noun priority weighting.
  - Hard `passes_subject_gate()` requiring core-noun / synonym match and rejecting
    mismatched sibling nouns, custom-print/OEM spam, and strong IP-risk keywords.
    CDN/dimension quality bonuses can NEVER override a failed subject gate.
  - Short-first multi-query ladder across ALL generated queries until >=3 high-confidence
    gated candidates are collected; abnormal teaser prices (<¥0.5 when costMin>=1.5)
    are deprioritized.
  - Cross-product deduplication (`imageSourceUrl`, `imageUrl`, and downloaded file `sha256`).
  - Strict cache check verifying file + `manifest[pid]==name` + `sidecar[pid].verifiedName==name`
    + `sidecar[pid].imageSourceUrl==prod.imageSourceUrl` + not flagged.
  - Zero-silent-mismatch: when 0 gated candidates match, logs `[ALERT]`, marks
    `imageConfidence: "flagged"`, and never saves an unrelated image.

NOTE: Does not modify `src/` and does not run `git push`.
"""

from __future__ import annotations

import argparse
import hashlib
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
ARCHIVE_IMG_ROOT = ROOT / "public" / "images" / "archive"
LEGACY_MANIFEST_NAME = ".manifest.json"
SOURCES_SIDECAR_NAME = ".image_sources.json"

MIN_TEXT_SCORE = 4.0
HIGH_CONF_TEXT_SCORE = 10.0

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

# Note: bare "模具" intentionally removed so dumpling/baking molds are never penalized.
JUNK_TITLE_PENALTIES = (
    "定做",
    "定制logo",
    "印logo",
    "代加工",
    "贴牌",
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

# Hard reject rules: (pattern, label, exemption_check_terms)
# Triggered ONLY when target product context does NOT contain any exemption term.
GLOBAL_HARD_REJECT_RULES: tuple[tuple[re.Pattern[str], str, tuple[str, ...]], ...] = (
    (re.compile(r"定金"), "定金", ("定金",)),
    (re.compile(r"补差价"), "补差价", ("补差价",)),
    (re.compile(r"运费链接"), "运费链接", ("运费链接",)),
    (re.compile(r"专拍"), "专拍", ("专拍",)),
    (re.compile(r"空盒"), "空盒", ("空盒",)),
    (re.compile(r"说明书"), "说明书", ("说明书",)),
    (re.compile(r"展架"), "展架", ("展架",)),
    (re.compile(r"海报"), "海报", ("海报",)),
    (re.compile(r"宣传单"), "宣传单", ("宣传单",)),
    (re.compile(r"代加工"), "代加工", ("代加工",)),
    (re.compile(r"\boem\b", re.I), "OEM", ("oem",)),
    (re.compile(r"贴牌"), "贴牌", ("贴牌",)),
    (re.compile(r"定制\s*logo", re.I), "定制logo", ("定制logo",)),
    (re.compile(r"印\s*logo", re.I), "印logo", ("印logo",)),
    (re.compile(r"logo\s*定制", re.I), "logo定制", ("logo定制",)),
    (re.compile(r"台历定制|日历定制"), "台历/日历定制", ("台历定制", "日历定制")),
    (re.compile(r"定制印刷|来稿印刷|来样定制|来稿定做|印刷定制"), "印刷定制", ("定制印刷", "来稿印刷", "来样定制")),
    (re.compile(r"广告台历|广告日历"), "广告台历", ("广告台历", "广告日历")),
    (re.compile(r"企业定制|批量定制|非现货|支持打样"), "企业/打样定制", ("企业定制", "批量定制")),
    (re.compile(r"源头工厂.{0,10}定制"), "源头工厂定制", ("源头工厂定制",)),
    (re.compile(r"加工定制|来图定制|批发价链接"), "定制/链接", ("加工定制", "来图定制")),
    # Mutual-exclusion common nouns (prevent cross-category substitution)
    (re.compile(r"饭盒袋"), "饭盒袋", ("饭盒袋", "饭盒", "便当")),
    (re.compile(r"保温袋"), "保温袋", ("保温袋", "保温", "饭盒", "便当", "奶茶保温")),
    (re.compile(r"便当包|便当袋"), "便当包", ("便当包", "便当袋", "便当", "饭盒")),
    (re.compile(r"门缝条|门缝密封条"), "门缝条", ("门缝", "密封条", "挡风条")),
    (re.compile(r"密封条"), "密封条", ("密封条", "门缝")),
    (re.compile(r"鼠标垫"), "鼠标垫", ("鼠标", "腕托", "护腕")),
    (re.compile(r"腕托|护腕垫"), "腕托", ("腕托", "护腕", "鼠标")),
    (re.compile(r"卷发筒|发卷"), "卷发筒", ("卷发筒", "发卷", "卷发")),
    (re.compile(r"手机壳"), "手机壳", ("手机壳",)),
    # Strong IP risk terms
    (re.compile(r"迪士尼|disney", re.I), "迪士尼IP", ("迪士尼", "disney")),
    (re.compile(r"三丽鸥|sanrio", re.I), "三丽鸥IP", ("三丽鸥", "sanrio")),
    (re.compile(r"库洛米|kuromi", re.I), "库洛米IP", ("库洛米", "kuromi")),
    (re.compile(r"labubu", re.I), "LabubuIP", ("labubu",)),
    (re.compile(r"肖恩羊"), "肖恩羊IP", ("肖恩羊",)),
    (re.compile(r"羊了个羊"), "羊了个羊IP", ("羊了个羊",)),
    (re.compile(r"泡泡玛特|pop\s*mart", re.I), "泡泡玛特IP", ("泡泡玛特", "popmart")),
    (re.compile(r"hello\s*kitty|玉桂狗|美乐蒂|帕恰狗|星黛露|玲娜贝儿", re.I), "卡通IP", ("hello kitty", "玉桂狗", "美乐蒂")),
)

INDUSTRIAL_MOLD_RE = re.compile(r"(开模|注塑模具|模具加工)")

SUPPLY_JUNK_RE = re.compile(
    r"(定金|补差价|运费链接|专拍|加工定制|联系客服|定制印刷|OEM|贴牌)",
    re.I,
)

DROPSHIP_HINT_RE = re.compile(
    r"(一件代发|代发|现货|24小时|48小时)"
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
    "2只装",
    "2条装",
    "2根装",
    "1双装",
    "6枚装",
    "6片装",
    "3支装",
    "20片装",
    "12个装",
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
    "小红书",
    "小红书同款",
    "跨境",
    "冬季",
    "免打孔",
    "免手捏",
    "防泼水",
    "奶油",
    "复古",
    "可爱",
    "双槽",
    "花边",
    "友好",
}

GENERIC_MODIFIERS = (
    "小红书同款",
    "原创风",
    "年末聚会",
    "多功能",
    "耐高温",
    "超细纤维",
    "高密度",
    "防割手",
    "免洗剂",
    "免打孔",
    "免手捏",
    "防泼水",
    "不伤墙",
    "羊羔绒",
    "记忆棉",
    "无痕",
    "食品级",
    "非乳胶",
    "可裁剪",
    "可折叠",
    "旋转",
    "省力",
    "手动",
    "自由",
    "加厚",
    "家用",
    "跨境",
    "便携",
    "双槽",
    "双扣",
    "速干",
    "新款",
    "套装",
    "组合",
    "冬季",
    "羊年",
    "2027",
    "2只装",
    "2个装",
    "6枚装",
    "6片装",
    "3支装",
    "20片装",
    "12个装",
    "2件装",
    "2条装",
    "1双装",
    "花边",
    "防滑",
    "奶油",
    "复古",
    "丝绒",
    "珍珠",
    "硬毛",
    "手撕",
    "撕撕乐",
    "365天",
    "烫金",
    "立体",
    "静电",
    "植绒",
    "镂空",
    "软萌",
    "迷你",
    "多格",
    "透明窗口",
    "透明",
    "大容量",
    "挂绳",
    "亲水",
    "沥水",
    "防油",
    "弹性",
    "均码",
    "碳钢",
    "粘贴",
    "干态",
    "通勤",
    "圆润",
    "旋钮",
    "标准",
    "碗形",
    "V型",
    "v型",
    "PET",
    "PP",
    "PU",
    "304",
    "不锈钢",
    "硅胶",
)

# Synonym groups: each rule defines
#   triggers: any term present in target product triggers this rule
#   groups: list of required synonym lists (AND across groups, OR within group)
#   reject: nouns that must NOT appear in candidate title (unless target also mentions them)
#   short_query: optional ultra-clean query hint for 1688 ladder (used if no coreNoun set)
CORE_SYNONYM_RULES: tuple[dict[str, Any], ...] = (
    {
        "triggers": ("饺子", "水饺", "压模夹"),
        "groups": [
            ("饺子器", "饺子模", "压模", "包饺子", "饺子夹", "水饺模", "水饺器", "饺子模具", "饺子神器"),
        ],
        "reject": ("饭盒袋", "保温袋", "便当包", "冰袋", "餐包", "饺子皮", "饺子盘"),
        "short_query": "包饺子器 压模",
    },
    {
        "triggers": ("抓夹", "鲨鱼夹", "盘发夹"),
        "groups": [
            ("抓夹", "鲨鱼夹", "盘发夹"),
        ],
        "reject": ("蝴蝶结", "发箍", "一字夹", "发圈", "刘海夹", "边夹", "bb夹", "头绳", "皮筋"),
        "short_query": "抓夹",
    },
    {
        "triggers": ("干发帽", "干发巾", "包头巾"),
        "groups": [
            ("干发帽", "干发巾", "包头巾", "浴帽", "干发毛巾"),
        ],
        "reject": ("卷发筒", "发卷", "发夹", "鸭嘴夹", "刘海卷"),
        "short_query": "干发帽",
    },
    {
        "triggers": ("卡包", "零钱卡包", "零钱包"),
        "groups": [
            ("卡包", "零钱包", "卡套", "短夹"),
        ],
        "reject": ("鼠标垫", "腕托", "护腕垫", "护照夹", "护照包"),
        "short_query": "零钱卡包",
    },
    {
        "triggers": ("收纳筐", "储物篮", "收纳篮", "收纳框"),
        "groups": [
            ("收纳筐", "储物篮", "收纳篮", "收纳框", "置物篮"),
        ],
        "reject": ("门缝", "密封条", "挡风条", "饭盒袋", "保温袋"),
        "short_query": "折叠收纳筐",
    },
    {
        "triggers": ("日历", "台历"),
        "groups": [
            ("日历", "台历"),
        ],
        "reject": ("定制印刷", "台历定制", "日历定制", "来稿印刷", "来样定制", "来稿定做", "企业定制", "oem", "logo定制", "贴牌", "广告台历", "印logo", "定制礼品", "定做", "定制logo", "定制"),
        "short_query": "桌面手撕日历",
    },
    {
        "triggers": ("斗篷", "披风"),
        "pet_only": True,
        "groups": [
            ("猫咪", "小型犬", "猫", "小狗", "宠物", "幼犬", "猫狗"),
            ("斗篷", "披风", "衣服", "披肩", "斗蓬"),
        ],
        "reject": ("中大型犬", "大型犬", "金毛", "拉布拉多", "萨摩耶", "德牧", "阿拉斯加", "哈士奇", "边牧", "巨贵", "大狗"),
        "short_query": "猫咪保暖斗篷",
    },
    {
        "triggers": ("缝隙清洁刷", "缝隙刷", "窗槽"),
        "groups": [
            ("缝隙刷", "清洁刷", "凹槽刷", "窗槽刷", "滑轨刷", "死角刷", "沟槽刷", "硬毛刷"),
        ],
        "reject": ("马桶刷", "鞋刷", "洗衣刷", "牙刷", "锅刷", "杯刷"),
        "short_query": "V型缝隙清洁刷",
    },
    {
        "triggers": ("削皮器", "削皮刀", "刮皮刀"),
        "groups": [("削皮器", "削皮刀", "刮皮刀", "刨皮器", "果蔬刨")],
        "reject": ("菜刀", "剪刀", "水果刀"),
        "short_query": "不锈钢削皮器",
    },
    {
        "triggers": ("开罐器", "罐头起子"),
        "groups": [("开罐器", "罐头起子", "罐头刀", "开瓶器")],
        "reject": ("电动", "充电", "开箱刀"),
        "short_query": "手动开罐器",
    },
    {
        "triggers": ("魔力擦", "纳米海绵"),
        "groups": [("魔力擦", "纳米海绵", "密胺海绵", "海绵擦")],
        "reject": ("钢丝球", "清洁剂", "洗洁精"),
        "short_query": "纳米海绵魔力擦",
    },
    {
        "triggers": ("红包封", "利是封", "红包"),
        "groups": [("红包", "利是封", "红包封", "红包袋")],
        "reject": ("信封袋", "档案袋", "定制logo"),
        "short_query": "2027羊年红包封",
    },
    {
        "triggers": ("窗花",),
        "groups": [("窗花", "静电贴", "玻璃贴", "福字贴")],
        "reject": ("地贴", "墙纸", "壁纸"),
        "short_query": "2027羊年植绒窗花",
    },
    {
        "triggers": ("锅盖收纳垫", "锅盖垫", "锅铲垫"),
        "groups": [("锅盖垫", "锅铲垫", "锅盖架", "沥水垫", "锅盖收纳")],
        "reject": ("隔热手套", "锅垫隔热", "杯垫"),
        "short_query": "硅胶锅盖收纳垫",
    },
    {
        "triggers": ("锅盖调料", "壁挂式锅盖", "锅盖架"),
        "groups": [("锅盖架", "置物架", "收纳架", "调料架")],
        "reject": ("微波炉架", "落地架", "推车"),
        "short_query": "壁挂锅盖收纳架",
    },
    {
        "triggers": ("护膝",),
        "groups": [("护膝", "护腿")],
        "reject": ("护腰", "护腕", "护肩"),
        "short_query": "羊羔绒保暖护膝",
    },
    {
        "triggers": ("收纳盒", "保鲜盒"),
        "groups": [("收纳盒", "保鲜盒", "整理盒", "沥水盒")],
        "reject": ("门缝", "密封条", "鞋盒"),
        "short_query": "冰箱透明沥水收纳盒",
    },
    {
        "triggers": ("钥匙扣", "毛绒挂件"),
        "groups": [("挂件", "钥匙扣", "包挂", "吊饰", "公仔")],
        "reject": ("手机壳", "贴纸"),
        "short_query": "2027羊年毛绒挂件",
    },
    {
        "triggers": ("奶茶收纳包", "手提小包", "迷你手提"),
        "groups": [("手提包", "托特包", "奶茶袋", "杯袋", "手提小包", "收纳包", "妈咪包", "午餐袋")],
        "reject": ("行李箱", "双肩包", "钱包", "卡包"),
        "short_query": "羊羔绒迷你手提包",
    },
    {
        "triggers": ("化妆包",),
        "groups": [("化妆包", "洗漱包", "彩妆包")],
        "reject": ("行李箱", "双肩包"),
        "short_query": "云朵手提化妆包",
    },
    {
        "triggers": ("笔袋",),
        "groups": [("笔袋", "文具袋", "文具盒", "铅笔袋")],
        "reject": ("书包", "笔记本"),
        "short_query": "大容量透明笔袋",
    },
    {
        "triggers": ("气垫粉扑", "粉扑"),
        "groups": [("粉扑", "气垫扑", "棉花糖粉扑")],
        "reject": ("粉底液", "气垫霜", "散粉"),
        "short_query": "非乳胶气垫粉扑",
    },
    {
        "triggers": ("硅胶烤盘", "空气炸锅"),
        "groups": [("烤盘", "硅胶垫", "硅胶碗", "烘焙垫", "炸锅垫", "硅胶篮")],
        "reject": ("空气炸锅整机", "烤箱", "吸油纸"),
        "short_query": "空气炸锅硅胶烤盘",
    },
    {
        "triggers": ("分隔收纳格", "分隔板", "隔断片"),
        "groups": [("分隔板", "隔断板", "隔断片", "分隔格", "抽屉分隔", "分隔片")],
        "reject": ("衣柜", "书柜"),
        "short_query": "抽屉自由分隔板",
    },
    {
        "triggers": ("门缝挡风", "门缝密封"),
        "groups": [("门缝", "密封条", "挡风条", "门底条")],
        "reject": ("收纳筐", "储物篮"),
        "short_query": "门缝挡风密封条",
    },
    {
        "triggers": ("鼠标腕托", "护腕垫"),
        "groups": [("腕托", "护腕垫", "手腕托", "护腕")],
        "reject": ("卡包", "零钱包"),
        "short_query": "毛绒鼠标腕托",
    },
    {
        "triggers": ("卷发筒",),
        "groups": [("卷发筒", "发卷", "刘海卷")],
        "reject": ("干发帽", "干发巾"),
        "short_query": "空气刘海卷发筒",
    },
    {
        "triggers": ("保温饭盒袋", "饭盒袋"),
        "groups": [("饭盒袋", "保温袋", "便当包", "带饭包", "餐包")],
        "reject": ("饺子", "压模", "收纳筐"),
        "short_query": "加厚铝箔保温饭盒袋",
    },
)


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
    text_score: float = 0.0
    quality_bonus: float = 0.0
    gate_passed: bool = False
    gate_reason: str = ""
    is_teaser: bool = False


def gbk_hex_encode(text: str) -> str:
    """Encode string into uppercase GBK hex (space -> 20) for www.1688.com/chanpin/-<HEX>.html."""
    cleaned = re.sub(r"[·•、，,。；;：:（）()【】\[\]/|]+", " ", text).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned.encode("gbk", errors="ignore").hex().upper()


def _product_context_text(product: dict[str, Any]) -> str:
    parts = [
        str(product.get("coreNoun") or ""),
        str(product.get("name") or ""),
        " ".join(str(k) for k in (product.get("sourcingKeywords") or [])),
    ]
    return " ".join(parts).lower()


def _strip_parentheticals(text: str) -> str:
    return re.sub(r"[（(][^）)]*[）)]", "", text).strip()


def _strip_generic_modifiers(text: str) -> str:
    cleaned = _strip_parentheticals(text)
    cleaned = re.sub(r"[·•、，,。；;：:/|\\]+", " ", cleaned)
    for mod in sorted(GENERIC_MODIFIERS, key=len, reverse=True):
        cleaned = cleaned.replace(mod, "")
    cleaned = re.sub(r"\d+\s*(?:个|只|件|条|支|枚|片|根|双|包|套|cm|ml|l)?装?", "", cleaned, flags=re.I)
    cleaned = re.sub(r"\s+", "", cleaned).strip()
    return cleaned


def _cn_ngrams(text: str, ns: tuple[int, ...] = (2, 3)) -> list[str]:
    """Generate overlapping Chinese character n-grams (fixes stride-2 miss bug!)."""
    out: list[str] = []
    seen: set[str] = set()
    for cn in re.findall(r"[\u4e00-\u9fff]{2,}", text):
        if len(cn) == 2:
            if cn not in seen:
                out.append(cn)
                seen.add(cn)
            continue
        for n in ns:
            if len(cn) < n:
                continue
            for i in range(len(cn) - n + 1):
                seg = cn[i : i + n]
                if seg not in seen:
                    out.append(seg)
                    seen.add(seg)
    return out


def _match_synonym_rules(product: dict[str, Any]) -> list[dict[str, Any]]:
    name_core = _strip_parentheticals(str(product.get("name") or "")).lower()
    core_noun = str(product.get("coreNoun") or "").strip().lower()
    full_ctx = _product_context_text(product)
    primary_ctx = f"{core_noun} {name_core}".strip()

    matched: list[dict[str, Any]] = []
    for rule in CORE_SYNONYM_RULES:
        if rule.get("pet_only"):
            if not any(k in full_ctx for k in ("猫", "狗", "犬", "宠物")):
                continue
        triggers = [t.lower() for t in rule["triggers"]]
        if any(t in primary_ctx for t in triggers):
            matched.append(rule)
    if not matched:
        for rule in CORE_SYNONYM_RULES:
            if rule.get("pet_only"):
                if not any(k in full_ctx for k in ("猫", "狗", "犬", "宠物")):
                    continue
            if any(t.lower() in full_ctx for t in rule["triggers"]):
                matched.append(rule)
                break
    return matched


def extract_core_subject(product: dict[str, Any]) -> tuple[list[list[str]], list[str]]:
    """
    Deterministically extract (required_groups, reject_nouns) for hard subject gating.
    - required_groups: list of synonym lists (candidate title must hit >=1 term in EVERY group).
    - reject_nouns: lowercase forbidden nouns (unless target product itself contains them).
    """
    ctx = _product_context_text(product)
    explicit_core = str(product.get("coreNoun") or "").strip().lower()
    explicit_rejects = [
        str(x).strip().lower()
        for x in (product.get("mustRejectNouns") or [])
        if str(x).strip()
    ]

    required_groups: list[list[str]] = []
    reject_nouns: list[str] = []

    def add_group(terms: list[str] | tuple[str, ...]) -> None:
        clean = []
        seen: set[str] = set()
        for t in terms:
            tl = t.strip().lower()
            if len(tl) >= 1 and tl not in seen:
                clean.append(tl)
                seen.add(tl)
        if clean and clean not in required_groups:
            required_groups.append(clean)

    def add_rejects(terms: list[str] | tuple[str, ...]) -> None:
        for t in terms:
            tl = t.strip().lower()
            if not tl or tl in reject_nouns:
                continue
            # Never reject a term that is actually part of the target product itself
            if tl in ctx:
                continue
            reject_nouns.append(tl)

    matched_rules = _match_synonym_rules(product)
    if matched_rules:
        # Use the most specific (first matched) rule's required groups
        best = matched_rules[0]
        for grp in best["groups"]:
            terms = list(grp)
            if explicit_core and len(best["groups"]) == 1 and explicit_core not in terms:
                terms.insert(0, explicit_core)
            add_group(terms)
        for rule in matched_rules:
            add_rejects(rule.get("reject") or ())
    elif explicit_core:
        core_terms = [explicit_core]
        core_terms.extend([g for g in _cn_ngrams(explicit_core, (2, 3)) if g not in STOP_TERMS])
        add_group(core_terms)
    else:
        name_stripped = _strip_generic_modifiers(str(product.get("name") or ""))
        if not name_stripped:
            name_stripped = _strip_parentheticals(str(product.get("name") or ""))
        tail_terms: list[str] = []
        cns = re.findall(r"[\u4e00-\u9fff]{2,}", name_stripped)
        if cns:
            head = cns[-1]
            for k in (4, 3, 2):
                if len(head) >= k:
                    seg = head[-k:].lower()
                    if seg not in STOP_TERMS and seg not in tail_terms:
                        tail_terms.append(seg)
            if not tail_terms:
                tail_terms.append(head.lower())
        elif name_stripped:
            tail_terms.append(name_stripped.lower())
        if tail_terms:
            add_group(tail_terms)

    add_rejects(explicit_rejects)
    return required_groups, reject_nouns


def passes_subject_gate(title: str, product: dict[str, Any]) -> tuple[bool, str]:
    """
    HARD subject gate. Returns (passed, reason).
    CDN/dimension/provider bonuses must NEVER override a failed subject gate.
    """
    title_clean = str(title or "").strip()
    if not title_clean:
        return False, "empty_title"
    title_low = title_clean.lower()
    ctx = _product_context_text(product)

    # 1. Global junk / cross-category mutual exclusion / IP risk terms
    for pat, label, exemptions in GLOBAL_HARD_REJECT_RULES:
        if any(ex.lower() in ctx for ex in exemptions):
            continue
        if pat.search(title_clean):
            return False, f"global_reject:{label}"

    # 2. Industrial mold rejection (only when target isn't a mold/dumpling/baking product)
    if INDUSTRIAL_MOLD_RE.search(title_clean):
        if not any(k in ctx for k in ("模", "饺子", "烘焙")):
            return False, "industrial_mold"

    # 3. Zodiac mismatch protection (when target specifies 羊年/2027)
    if "羊年" in ctx or "2027" in ctx:
        for ch, label in ZODIAC_YEARS.items():
            if ch != "羊" and label in title_low and label not in ctx:
                return False, f"wrong_zodiac:{label}"

    # 4. Product-specific core noun synonym gate & negative nouns
    required_groups, reject_nouns = extract_core_subject(product)
    for rn in reject_nouns:
        if rn in title_low:
            return False, f"reject_noun:{rn}"

    if not required_groups:
        return False, "no_core_subject"

    for grp in required_groups:
        if not any(term in title_low for term in grp):
            return False, f"missing_core:{'/'.join(grp[:3])}"

    return True, "ok"


def _derive_short_core_query(product: dict[str, Any]) -> str:
    explicit = str(product.get("coreNoun") or "").strip()
    if explicit:
        return explicit
    ctx = _product_context_text(product)
    rules = _match_synonym_rules(product)
    if rules and rules[0].get("short_query"):
        sq = str(rules[0]["short_query"])
        # Enrich generic short query with key distinguishing texture/style word if present
        if sq == "抓夹":
            if "丝绒" in ctx:
                return "丝绒抓夹"
            if "珍珠" in ctx:
                return "珍珠抓夹"
        elif sq == "干发帽":
            if "双扣" in ctx:
                return "双扣干发帽"
        elif sq == "零钱卡包":
            if "复古" in ctx:
                return "复古零钱卡包"
        return sq
    stripped = _strip_generic_modifiers(str(product.get("name") or ""))
    if stripped and 2 <= len(stripped) <= 8:
        return stripped
    if stripped:
        return stripped[-6:]
    return _strip_parentheticals(str(product.get("name") or ""))[:8]


def _pick_key_attribute(product: dict[str, Any], core_q: str) -> str:
    ctx = f"{product.get('name', '')} {' '.join(product.get('sourcingKeywords') or [])}"
    attrs = (
        "珍珠", "丝绒", "小型犬", "猫", "PP", "PET", "PU", "木座", "手撕",
        "V型", "双扣", "超细纤维", "折叠", "镂空", "复古", "胶卷", "拉链",
        "羊羔绒", "魔术贴", "硬毛", "旋转", "手动", "纳米", "抽屉", "壁挂",
        "植绒", "静电", "烫金", "立体", "防油", "沥水", "防滑",
    )
    for a in attrs:
        if a.lower() in ctx.lower() and a.lower() not in core_q.lower():
            return a
    return ""


def build_query_list(product: dict[str, Any]) -> list[str]:
    """
    Short-first multi-query ladder:
      1) Ultra-clean 2-6 char core noun (`coreNoun` or stripped/canonical short phrase)
      2) Core noun + key distinguishing attribute
      3-5) Concise sourcingKeywords / core product name
    """
    candidates: list[str] = []

    def add_q(q: str) -> None:
        qs = re.sub(r"\s+", " ", str(q or "")).strip()
        if qs and qs not in candidates:
            candidates.append(qs)

    core_q = _derive_short_core_query(product)
    add_q(core_q)

    # Query 2: core noun + key attribute (if available)
    attr = _pick_key_attribute(product, core_q)
    if attr:
        add_q(f"{core_q} {attr}")

    # Helpful extra concise pairing for tricky categories
    ctx = _product_context_text(product)
    if "饺子" in ctx:
        add_q("包饺子器 压模夹")
        add_q("饺子模具 PP")
    elif "抓夹" in ctx and "珍珠" in ctx:
        add_q("丝绒珍珠抓夹")
        add_q("丝绒鲨鱼夹")
    elif "干发帽" in ctx:
        add_q("双扣干发帽 吸水")
        add_q("超细纤维干发帽")
    elif "日历" in ctx and "手撕" in ctx:
        add_q("2027羊年手撕日历")
        add_q("木座手撕台历")
    elif "斗篷" in ctx and ("猫" in ctx or "宠物" in ctx):
        add_q("猫咪斗篷 羊羔绒")
        add_q("小型犬披风 新年")
    elif "缝隙" in ctx and "刷" in ctx:
        add_q("V型硬毛缝隙刷 3支装")
        add_q("窗槽缝隙刷 硬毛")
    elif "卡包" in ctx and "零钱" in ctx:
        add_q("复古PU零钱卡包")
        add_q("挂绳拉链卡包")
    elif "收纳筐" in ctx and "折叠" in ctx:
        add_q("可折叠镂空收纳筐")
        add_q("窄口塑料储物篮")

    for kw in product.get("sourcingKeywords") or []:
        add_q(str(kw))

    return candidates[:6]


def extract_tokens(product: dict[str, Any]) -> tuple[list[str], list[str], list[str]]:
    """
    Return (primary_tokens, secondary_tokens, tail_nouns) using overlapping 2/3-grams
    and Chinese compound head-noun (tail) priority weighting.
    """
    primary: list[str] = []
    secondary: list[str] = []
    tail_nouns: list[str] = []

    def add_unique(target: list[str], tok: str) -> None:
        t = tok.strip().lower()
        if len(t) < 2 or t in STOP_TERMS:
            return
        if t not in target:
            target.append(t)

    # Tail nouns from coreNoun & stripped product name
    name_core = _strip_parentheticals(str(product.get("name") or ""))
    core_noun = str(product.get("coreNoun") or "").strip()
    for src in (core_noun, _strip_generic_modifiers(name_core), name_core):
        if not src:
            continue
        for cn in re.findall(r"[\u4e00-\u9fff]{2,}", src):
            for k in (4, 3, 2):
                if len(cn) >= k:
                    seg = cn[-k:]
                    if seg not in STOP_TERMS:
                        add_unique(tail_nouns, seg)
                        add_unique(primary, seg)

    kws = [str(k).strip() for k in (product.get("sourcingKeywords") or []) if str(k).strip()]
    primary_sources = [core_noun] if core_noun else []
    if kws:
        primary_sources.append(kws[0])

    for text in primary_sources:
        for chunk in re.split(r"[\s·•、，,/（）()]+", text):
            if not chunk:
                continue
            add_unique(primary, chunk)
            for m in re.findall(r"[A-Za-z0-9]{2,}", chunk):
                add_unique(primary, m)
            for gram in _cn_ngrams(chunk, (2, 3)):
                add_unique(primary, gram)

    for text in [name_core, *kws[1:]]:
        for chunk in re.split(r"[\s·•、，,/（）()]+", text):
            if not chunk:
                continue
            add_unique(secondary, chunk)
            for m in re.findall(r"[A-Za-z0-9]{2,}", chunk):
                add_unique(secondary, m)
            for gram in _cn_ngrams(chunk, (2, 3)):
                if gram not in primary:
                    add_unique(secondary, gram)

    return primary[:28], secondary[:32], tail_nouns[:10]


def is_blocked_url(url: str) -> bool:
    low = url.lower()
    return any(b in low for b in BLOCKED_HOST_KEYWORDS)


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


def score_candidate(cand: PhotoCandidate, product: dict[str, Any]) -> float:
    """
    Score candidate with hard subject gate and cleanly separated
    `text_score` (must >= MIN_TEXT_SCORE) vs `quality_bonus`.
    """
    passed, gate_reason = passes_subject_gate(cand.title, product)
    cand.gate_passed = passed
    cand.gate_reason = gate_reason
    if not passed:
        cand.text_score = -100.0
        cand.quality_bonus = 0.0
        cand.score = -100.0
        return cand.score

    title_low = cand.title.lower()
    query_ctx = _product_context_text(product)
    primary, secondary, tail_nouns = extract_tokens(product)

    text_score = 0.0
    for tok in primary:
        if tok in title_low:
            text_score += 3.0 if len(tok) >= 3 else 2.0
    for tok in secondary:
        if tok in title_low and tok not in primary:
            text_score += 1.0
    # Tail head-noun priority bonus (Chinese compound head noun sits at the tail)
    for tn in tail_nouns:
        if tn in title_low:
            text_score += 2.5 if len(tn) >= 3 else 1.5

    # Core synonym match bonus guarantees clean hits clear MIN_TEXT_SCORE
    required_groups, _ = extract_core_subject(product)
    for grp in required_groups:
        if any(term in title_low for term in grp):
            text_score += 3.0

    # Specific attribute & disambiguation boosts
    if "粉扑" in query_ctx and "美妆蛋" not in query_ctx and "美妆蛋" in title_low:
        text_score -= 4.0
    if "气垫粉扑" in query_ctx and "气垫" in title_low and "粉扑" in title_low:
        text_score += 3.0
    if "硅胶烤盘" in query_ctx and "硅胶" not in title_low:
        text_score -= 4.0
    if "硅胶烤盘" in query_ctx and "分隔板" in title_low and "烤盘" not in title_low:
        text_score -= 4.0
    if "免粘贴" in query_ctx and "免粘" in title_low:
        text_score += 2.0
    if "羊年" in query_ctx or "2027" in query_ctx:
        if "2027" in title_low or "羊年" in title_low:
            text_score += 3.0
    if "窗花" in query_ctx and "窗花" in title_low:
        text_score += 2.5
    if "福字" in query_ctx and "福字" in title_low:
        text_score += 1.5
    if "植绒" in query_ctx and "植绒" in title_low:
        text_score += 2.0
    if "v型" in query_ctx and ("v型" in title_low or "v形" in title_low):
        text_score += 4.5
    if "3支" in query_ctx and any(k in title_low for k in ("3支", "三支", "3件", "套装")):
        text_score += 2.5
    if "手撕" in query_ctx and any(k in title_low for k in ("手撕", "撕撕", "每日一页", "365")):
        text_score += 4.0
    if "木座" in query_ctx and any(k in title_low for k in ("木座", "木架", "底座", "木质")):
        text_score += 2.5
    if "抓夹" in query_ctx and "丝绒" in query_ctx and any(k in title_low for k in ("丝绒", "绒面", "植绒")):
        text_score += 3.0
    if "抓夹" in query_ctx and "珍珠" in query_ctx and "珍珠" in title_low:
        text_score += 3.0
    if "斗篷" in query_ctx and any(k in title_low for k in ("猫咪", "小型犬", "幼犬")):
        text_score += 3.5
    if "折叠" in query_ctx and "折叠" in title_low:
        text_score += 3.0
    if "镂空" in query_ctx and "镂空" in title_low:
        text_score += 2.0
    if "双扣" in query_ctx and any(k in title_low for k in ("双扣", "两扣", "双纽扣", "2扣")):
        text_score += 3.5
    if "胶卷" in query_ctx and "胶卷" in title_low:
        text_score += 3.5
    if "复古" in query_ctx and "复古" in title_low:
        text_score += 2.0

    for bad in JUNK_TITLE_PENALTIES:
        if bad in title_low:
            text_score -= 4.0

    # Quality bonus kept strictly separate so it can NEVER rescue weak text matches
    quality_bonus = 0.0
    img_low = cand.image_url.lower()
    if any(cdn in img_low for cdn in ECOM_CDN_KEYWORDS):
        quality_bonus += 1.5
    if cand.provider == "1688":
        quality_bonus += 1.0
    if cand.width > 0 and cand.height > 0:
        if cand.width < 300 or cand.height < 300:
            quality_bonus -= 10.0
        elif cand.width >= 500 and cand.height >= 500:
            quality_bonus += 1.0
        ratio = cand.width / max(cand.height, 1)
        if 0.65 <= ratio <= 1.55:
            quality_bonus += 0.8

    # Abnormal teaser price check (e.g., ¥0.07/¥0.20 single-piece teasers)
    p_num = _parse_numeric_price(cand.price)
    cost_min = float(product.get("costMin") or 0)
    cand.is_teaser = bool(p_num is not None and p_num < 0.5 and cost_min >= 1.5)
    if cand.is_teaser:
        quality_bonus -= 6.0

    cand.text_score = round(text_score, 2)
    cand.quality_bonus = round(quality_bonus, 2)
    cand.score = round(text_score + quality_bonus, 2)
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
        for gram in _cn_ngrams(low, (2, 3)):
            if gram not in STOP_TERMS and gram not in seen:
                tokens.append(gram)
                seen.add(gram)
    return tokens


def probe_1688_supply(query: str, timeout: int = 12) -> dict[str, Any]:
    """
    Zero-token 1688 wholesale supply probe reusing SSR application/ld+json.

    Price purity rule: if fewer than 3 offers match the query tokens, NEVER fall back
    to mixing unrelated `clean_prices` into `medianPrice` — return `medianPrice: None`
    and `priceConfidence: "low"`. Also reports `dropshipHintCount` for dropship scoring.
    """
    fetched_at = datetime.now(CN_TZ).isoformat(timespec="seconds")
    clean_query = str(query or "").strip()
    empty_res: dict[str, Any] = {
        "ok": False,
        "query": clean_query,
        "sampleCount": 0,
        "matchedCount": 0,
        "dropshipHintCount": 0,
        "priceConfidence": "low",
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
    matched_prices: list[float] = []
    matched_count = 0
    dropship_hint_count = 0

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

        title_low = title.lower()
        hits = sum(1 for tok in q_tokens if tok in title_low) if q_tokens else 1
        needed = 1 if len(q_tokens) <= 2 else 2
        if hits >= needed:
            matched_count += 1
            matched_prices.append(price)
            if DROPSHIP_HINT_RE.search(title):
                dropship_hint_count += 1

    if len(matched_prices) < 3:
        return {
            "ok": True,
            "query": clean_query,
            "sampleCount": len(raw_items),
            "matchedCount": matched_count,
            "dropshipHintCount": dropship_hint_count,
            "priceConfidence": "low",
            "medianPrice": None,
            "p25Price": None,
            "p75Price": None,
            "fetchedAt": fetched_at,
        }

    price_pool = sorted(matched_prices)
    confidence = "high" if len(price_pool) >= 8 else "medium"
    return {
        "ok": True,
        "query": clean_query,
        "sampleCount": len(raw_items),
        "matchedCount": matched_count,
        "dropshipHintCount": dropship_hint_count,
        "priceConfidence": confidence,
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
        img = re.sub(r"\.jpg_\d+x\d+q\d+\.jpg$", ".jpg", raw_img)
        if not img.startswith("http") or img in seen or is_blocked_url(img):
            img = thumb
        if not img.startswith("http") or img in seen or is_blocked_url(img):
            continue
        w = int(it.get("width") or 0) if str(it.get("width") or "").isdigit() else 0
        h = int(it.get("height") or 0) if str(it.get("height") or "").isdigit() else 0
        if (w and w < 300) or (h and h < 300):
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


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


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


def download_and_compress(
    cand: PhotoCandidate,
    dest: Path,
    max_dim: int = 800,
    quality: int = 78,
    *,
    disallowed_sha256: set[str] | None = None,
) -> tuple[bool, int, int, str]:
    referer_map = {
        "1688": "https://www.1688.com/",
        "so": "https://image.so.com/",
        "bing": "https://cn.bing.com/",
    }
    headers = {**BASE_HEADERS, "Referer": referer_map.get(cand.provider, "https://www.baidu.com/")}
    tmp = dest.with_suffix(".tmp.img")
    staged = dest.with_suffix(".staged.jpg")
    try:
        req = urllib.request.Request(cand.image_url, headers=headers)
        with urllib.request.urlopen(req, timeout=14, context=SSL_CTX) as resp:
            ctype = (resp.headers.get("Content-Type") or "").lower()
            if "text/html" in ctype or "application/json" in ctype:
                return (False, 0, 0, "")
            data = resp.read()
        if not is_valid_image_bytes(data):
            return (False, 0, 0, "")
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
                    str(staged),
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=True,
            )
            tmp.unlink(missing_ok=True)
        else:
            tmp.replace(staged)

        if not staged.exists() or staged.stat().st_size < 6000:
            staged.unlink(missing_ok=True)
            return (False, 0, 0, "")
        w, h = get_image_dimensions(staged)
        if (w and w < 300) or (h and h < 300):
            staged.unlink(missing_ok=True)
            return (False, 0, 0, "")
        digest = file_sha256(staged)
        if disallowed_sha256 and digest in disallowed_sha256:
            staged.unlink(missing_ok=True)
            return (False, 0, 0, "")
        staged.replace(dest)
        return (True, w, h, digest)
    except Exception:
        tmp.unlink(missing_ok=True)
        staged.unlink(missing_ok=True)
        return (False, 0, 0, "")


def find_ranked_candidates(
    product: dict[str, Any],
    source: str,
    *,
    used_source_urls: set[str] | None = None,
    used_image_urls: set[str] | None = None,
) -> list[PhotoCandidate]:
    """
    Query across ALL ladder queries until >=3 high-confidence non-teaser gated candidates exist.
    Every provider (1688, so, bing) MUST pass `passes_subject_gate` and `text_score >= MIN_TEXT_SCORE`.
    """
    queries = build_query_list(product)
    providers = ["1688", "so", "bing"] if source == "auto" else [source]
    fetchers = {
        "1688": fetch_1688_candidates,
        "so": fetch_so_candidates,
        "bing": fetch_bing_candidates,
    }
    used_srcs = used_source_urls or set()
    used_imgs = used_image_urls or set()

    for prov in providers:
        fn = fetchers[prov]
        collected: list[PhotoCandidate] = []
        seen_img: set[str] = set()
        for q in queries:
            for cand in fn(q):
                if cand.image_url in seen_img:
                    continue
                if cand.image_url in used_imgs or (cand.source_url and cand.source_url in used_srcs):
                    continue
                seen_img.add(cand.image_url)
                score_candidate(cand, product)
                if cand.gate_passed and cand.text_score >= MIN_TEXT_SCORE:
                    collected.append(cand)
            strong_non_teaser = sum(
                1 for c in collected if (not c.is_teaser) and c.text_score >= HIGH_CONF_TEXT_SCORE
            )
            if strong_non_teaser >= 3:
                break
        if collected:
            collected.sort(key=lambda c: (not c.is_teaser, c.score), reverse=True)
            return collected
    return []


def is_existing_cache_valid(
    pid: str,
    pname: str,
    prod_source_url: str,
    target: Path,
    legacy_manifest: dict[str, str],
    sources_sidecar: dict[str, dict[str, Any]],
) -> bool:
    """
    Strict cache check verifying ALL conditions:
      1) Local `.jpg` exists and >= 6KB
      2) `manifest[pid] == pname`
      3) `sidecar[pid].get("verifiedName") == pname`
      4) `sidecar[pid].get("imageSourceUrl") == prod_source_url` (when prod has one)
      5) `sidecar[pid].get("imageConfidence") != "flagged"`
    """
    if not target.exists() or target.stat().st_size < 6000:
        return False
    if legacy_manifest.get(pid) != pname:
        return False
    entry = sources_sidecar.get(pid) or {}
    if entry.get("verifiedName") != pname:
        return False
    if entry.get("imageConfidence") == "flagged":
        return False
    if prod_source_url and entry.get("imageSourceUrl") != prod_source_url:
        return False
    return True


def collect_data_files(include_archive: bool) -> list[Path]:
    """By default return ONLY `public/data/trends.json` so archives remain immutable."""
    files: list[Path] = []
    if TRENDS_PATH.exists():
        files.append(TRENDS_PATH)
    if include_archive and ARCHIVE_DIR.exists():
        for p in sorted(ARCHIVE_DIR.glob("*.json")):
            if p.name == "index.json":
                continue
            files.append(p)
    return files


def _process_dataset(
    df: Path,
    *,
    is_archive: bool,
    img_dir: Path,
    custom_out: bool,
    args: argparse.Namespace,
    now_str: str,
) -> tuple[int, int, int]:
    try:
        payload = json.loads(df.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"[warn] skip unreadable JSON {df}: {exc}", file=sys.stderr)
        return (0, 0, 1)

    products = payload.get("products")
    if not isinstance(products, list):
        return (0, 0, 0)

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

    only_ids = {x.strip() for x in args.only.split(",") if x.strip()} if args.only else None

    # Pre-seed cross-product dedup sets from products NOT being refreshed right now
    used_source_urls: set[str] = set()
    used_image_urls: set[str] = set()
    used_sha256: set[str] = set()
    for prod in products:
        if not isinstance(prod, dict) or not prod.get("id"):
            continue
        pid = str(prod["id"])
        will_refresh = (args.force and (not only_ids or pid in only_ids))
        if will_refresh:
            continue
        entry = sources_sidecar.get(pid) or {}
        if entry.get("imageSourceUrl"):
            used_source_urls.add(str(entry["imageSourceUrl"]))
        if entry.get("imageUrl"):
            used_image_urls.add(str(entry["imageUrl"]))
        if entry.get("sha256"):
            used_sha256.add(str(entry["sha256"]))
        elif (img_dir / f"{pid}.jpg").exists() and (img_dir / f"{pid}.jpg").stat().st_size >= 6000:
            used_sha256.add(file_sha256(img_dir / f"{pid}.jpg"))

    fetched_count = 0
    skipped_count = 0
    failed_count = 0
    file_changed = False
    rel_prefix = f"./images/archive/{df.stem}" if is_archive else "./images/products"

    label = f"{df.relative_to(ROOT)} [archive->{img_dir.relative_to(ROOT)}]" if is_archive else str(df.relative_to(ROOT))
    print(f"\n=== Processing {label} ({len(products)} products) ===")

    for prod in products:
        if not isinstance(prod, dict) or not prod.get("id") or not prod.get("name"):
            continue
        pid = str(prod["id"])
        pname = str(prod["name"])
        prod_src = str(prod.get("imageSourceUrl") or "")
        if only_ids and pid not in only_ids:
            continue

        target = img_dir / f"{pid}.jpg"
        rel_path = f"{rel_prefix}/{pid}.jpg"

        if not args.force and is_existing_cache_valid(
            pid, pname, prod_src, target, legacy_manifest, sources_sidecar
        ):
            skipped_count += 1
            known_src = (sources_sidecar.get(pid) or {}).get("imageSourceUrl")
            if not is_archive and not custom_out and not args.dry_run:
                if prod.get("image") != rel_path:
                    prod["image"] = rel_path
                    file_changed = True
                if known_src and prod.get("imageSourceUrl") != known_src:
                    prod["imageSourceUrl"] = known_src
                    file_changed = True
            continue

        if args.limit and fetched_count >= args.limit:
            continue

        ranked = find_ranked_candidates(
            prod,
            args.source,
            used_source_urls=used_source_urls,
            used_image_urls=used_image_urls,
        )
        if not ranked:
            print(
                f"[ALERT] flagged photo for {pid} ({pname}) — 0 candidates passed subject gate",
                file=sys.stderr,
            )
            failed_count += 1
            if not args.dry_run:
                prev = dict(sources_sidecar.get(pid) or {})
                prev.update({
                    "name": pname,
                    "verifiedName": pname,
                    "coreNoun": _derive_short_core_query(prod),
                    "imageConfidence": "flagged",
                    "updatedAt": now_str,
                })
                sources_sidecar[pid] = prev
            continue

        if args.dry_run:
            top = ranked[min(args.candidate_index, len(ranked) - 1)]
            print(
                f"[dry] {pid:14s} | {top.provider:4s} | text={top.text_score:4.1f} score={top.score:5.1f} | "
                f"teaser={int(top.is_teaser)} n={len(ranked):2d} | {top.title[:34]} | src={top.source_url}"
            )
            used_source_urls.add(top.source_url)
            used_image_urls.add(top.image_url)
            fetched_count += 1
            if args.delay > 0:
                time.sleep(args.delay)
            continue

        picked: PhotoCandidate | None = None
        dims = (0, 0)
        digest = ""
        for cand in ranked[args.candidate_index : args.candidate_index + 12]:
            if cand.source_url in used_source_urls or cand.image_url in used_image_urls:
                continue
            ok, w, h, sha = download_and_compress(
                cand,
                target,
                max_dim=args.max_dim,
                quality=args.quality,
                disallowed_sha256=used_sha256,
            )
            if ok:
                picked = cand
                dims = (w, h)
                digest = sha
                break

        if not picked:
            print(
                f"[ALERT] flagged photo for {pid} ({pname}) — all gated candidate downloads failed or duplicated",
                file=sys.stderr,
            )
            failed_count += 1
            prev = dict(sources_sidecar.get(pid) or {})
            prev.update({
                "name": pname,
                "verifiedName": pname,
                "coreNoun": _derive_short_core_query(prod),
                "imageConfidence": "flagged",
                "updatedAt": now_str,
            })
            sources_sidecar[pid] = prev
            continue

        confidence = "high" if (picked.text_score >= HIGH_CONF_TEXT_SCORE and not picked.is_teaser) else "medium"
        size_kb = target.stat().st_size // 1024
        print(
            f"[ok] {pid:14s} | {picked.provider:4s} | {dims[0]}x{dims[1]} {size_kb:3d}KB | "
            f"conf={confidence:6s} text={picked.text_score:4.1f} score={picked.score:5.1f} | "
            f"¥{picked.price or '?':>5s} | {picked.title[:34]} | src={picked.source_url}"
        )

        meta = {
            "name": pname,
            "verifiedName": pname,
            "coreNoun": _derive_short_core_query(prod),
            "image": rel_path,
            "imageUrl": picked.image_url,
            "imageSourceUrl": picked.source_url,
            "provider": picked.provider,
            "imageMatchTitle": picked.title,
            "offerTitle": picked.title,
            "offerPrice": picked.price,
            "query": picked.query,
            "textScore": picked.text_score,
            "qualityBonus": picked.quality_bonus,
            "score": picked.score,
            "imageConfidence": confidence,
            "sha256": digest,
            "width": dims[0],
            "height": dims[1],
            "updatedAt": now_str,
        }
        sources_sidecar[pid] = meta
        used_source_urls.add(picked.source_url)
        used_image_urls.add(picked.image_url)
        used_sha256.add(digest)
        fetched_count += 1

        # NEVER mutate archive JSON snapshots — only update trends.json
        if not is_archive and not custom_out:
            prod["image"] = rel_path
            prod["imageSourceUrl"] = picked.source_url
            legacy_manifest[pid] = pname
            file_changed = True
        elif not custom_out:
            legacy_manifest[pid] = pname

        if args.delay > 0:
            time.sleep(args.delay)

    if file_changed and not args.dry_run and not is_archive and not custom_out:
        df.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[saved] updated image/imageSourceUrl in {df.relative_to(ROOT)}")

    if not args.dry_run:
        sources_sidecar_path.write_text(json.dumps(sources_sidecar, ensure_ascii=False, indent=2), encoding="utf-8")
        if not custom_out:
            legacy_manifest_path.write_text(json.dumps(legacy_manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    return (fetched_count, skipped_count, failed_count)


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch real product reference photos (zero-token, no AI).")
    parser.add_argument("--source", choices=["auto", "1688", "so", "bing"], default="auto")
    parser.add_argument("--only", help="Comma-separated product IDs to process")
    parser.add_argument("--limit", type=int, default=0, help="Max products to fetch per dataset (0 = unlimited)")
    parser.add_argument("--candidate-index", type=int, default=0, help="Start from Nth ranked candidate")
    parser.add_argument("--force", action="store_true", help="Re-fetch even if local .jpg already exists")
    parser.add_argument("--dry-run", action="store_true", help="Search and score only; do not write files")
    parser.add_argument(
        "--include-archive",
        action="store_true",
        help="Also fetch archive snapshot images into public/images/archive/{date}/ (never mutates archive JSON)",
    )
    parser.add_argument(
        "--no-archive",
        action="store_true",
        help="Only process public/data/trends.json (default; retained for backward compatibility)",
    )
    parser.add_argument("--out-dir", help="Write downloaded images to a custom folder instead of public/images/products")
    parser.add_argument("--delay", type=float, default=0.35, help="Seconds to sleep between live product lookups")
    parser.add_argument("--quality", type=int, default=78, help="JPEG compression quality for sips (default: 78)")
    parser.add_argument("--max-dim", type=int, default=800, help="Max pixel width/height for sips (default: 800)")
    args = parser.parse_args()

    include_archive = bool(args.include_archive and not args.no_archive)
    custom_out = Path(args.out_dir).resolve() if args.out_dir else None
    data_files = collect_data_files(include_archive=include_archive)
    if not data_files:
        print("[err] no data files found under public/data/", file=sys.stderr)
        return 1

    now_str = datetime.now(CN_TZ).strftime("%Y-%m-%d %H:%M")
    total_fetched = 0
    total_skipped = 0
    total_failed = 0

    for df in data_files:
        is_archive = df != TRENDS_PATH
        if custom_out:
            img_dir = custom_out / df.stem if is_archive else custom_out
        elif is_archive:
            img_dir = ARCHIVE_IMG_ROOT / df.stem
        else:
            img_dir = DEFAULT_IMG_DIR

        f_cnt, s_cnt, fail_cnt = _process_dataset(
            df,
            is_archive=is_archive,
            img_dir=img_dir,
            custom_out=bool(custom_out),
            args=args,
            now_str=now_str,
        )
        total_fetched += f_cnt
        total_skipped += s_cnt
        total_failed += fail_cnt

    print(f"\nSummary: fetched={total_fetched}, skipped={total_skipped}, failed={total_failed}")
    return 0 if total_failed == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
