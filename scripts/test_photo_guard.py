#!/usr/bin/env python3
"""Regression tests for Photo-Guard, archive isolation, supply probe purity, and dropship alignment."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import collect_signals
import fetch_real_photos as frp
import helium_enrich


def _load_products_by_id() -> dict[str, dict]:
    trends = json.loads(frp.TRENDS_PATH.read_text(encoding="utf-8"))
    return {p["id"]: p for p in trends["products"]}


class TestPhotoGuard(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.products = _load_products_by_id()

    def test_overlapping_tokenization(self) -> None:
        dumpling_grams = frp._cn_ngrams("包饺子压模夹", (2, 3))
        self.assertIn("饺子", dumpling_grams)
        self.assertIn("压模", dumpling_grams)

        cap_grams = frp._cn_ngrams("超细纤维双扣速干干发帽", (2, 3))
        self.assertIn("干发帽", cap_grams)
        self.assertIn("干发", cap_grams)

    def test_home8_dumpling_mold_gate_and_no_mold_penalty(self) -> None:
        prod = self.products["home-8"]
        ok_bad, reason_bad = frp.passes_subject_gate("保温饭盒袋便当手提包学生带饭", prod)
        self.assertFalse(ok_bad, reason_bad)
        ok_bad2, _ = frp.passes_subject_gate("加厚铝箔保温袋野餐包", prod)
        self.assertFalse(ok_bad2)

        for good_title in ("家用手动包饺子器压模夹波浪花边", "食品级PP饺子压模饺子模具2只装"):
            ok, reason = frp.passes_subject_gate(good_title, prod)
            self.assertTrue(ok, f"Expected pass for {good_title}, got {reason}")

        # Confirm bare "模具" is NOT penalized!
        cand_no_mold = frp.PhotoCandidate(
            provider="1688",
            title="家用PP包饺子器压模夹2只装",
            image_url="https://cbu01.alicdn.com/img/ibank/a.jpg",
            source_url="https://detail.1688.com/offer/1.html",
            query="包饺子器 压模",
            price="4.5",
        )
        cand_with_mold = frp.PhotoCandidate(
            provider="1688",
            title="家用PP包饺子器压模夹饺子模具2只装",
            image_url="https://cbu01.alicdn.com/img/ibank/b.jpg",
            source_url="https://detail.1688.com/offer/2.html",
            query="包饺子器 压模",
            price="4.5",
        )
        frp.score_candidate(cand_no_mold, prod)
        frp.score_candidate(cand_with_mold, prod)
        self.assertTrue(cand_with_mold.gate_passed)
        self.assertGreaterEqual(cand_with_mold.text_score, cand_no_mold.text_score)

    def test_xiaohongshu3_claw_clip_gate(self) -> None:
        prod = self.products["xiaohongshu-3"]
        ok_bad, _ = frp.passes_subject_gate("法式复古珍珠丝绒蝴蝶结发夹少女头饰", prod)
        self.assertFalse(ok_bad)
        ok_bad2, _ = frp.passes_subject_gate("酒红色丝绒发箍洗脸头箍", prod)
        self.assertFalse(ok_bad2)

        for good_title in ("酒红色丝绒珍珠抓夹大号高级感盘发", "复古丝绒珍珠鲨鱼夹两件装"):
            ok, reason = frp.passes_subject_gate(good_title, prod)
            self.assertTrue(ok, f"Expected pass for {good_title}, got {reason}")

    def test_xiaohongshu1_desk_calendar_gate(self) -> None:
        prod = self.products["xiaohongshu-1"]
        for bad_title in (
            "2027羊年台历定制印刷企业LOGO广告台历",
            "2027台历定制OEM贴牌礼品摆件",
            "2027 年正能量手撕日历定制 每日一撕鸡汤语录桌面台历来稿印刷",
            "迪士尼2027桌面日历米奇联名款",
            "2027羊年卡通月历桌面台历定制礼品",
        ):
            ok, reason = frp.passes_subject_gate(bad_title, prod)
            self.assertFalse(ok, f"Expected reject for {bad_title}, got {reason}")

        for good_title in ("2027羊年手撕日历桌面摆件木座365天", "创意桌面日历每日一页撕撕乐台历"):
            ok, reason = frp.passes_subject_gate(good_title, prod)
            self.assertTrue(ok, f"Expected pass for {good_title}, got {reason}")

    def test_shopee4_dry_hair_cap_gate(self) -> None:
        prod = self.products["shopee-4"]
        ok_bad, _ = frp.passes_subject_gate("6个装空气刘海卷发筒固定神器自粘发卷", prod)
        self.assertFalse(ok_bad)

        ok_good, reason = frp.passes_subject_gate("超细纤维双扣干发帽吸水速干包头巾2条装", prod)
        self.assertTrue(ok_good, reason)

    def test_xiaohongshu5_pet_cloak_gate(self) -> None:
        prod = self.products["xiaohongshu-5"]
        for bad_title in (
            "拉布拉多大型犬冬天加厚披风",
            "宠物冬天衣服中大型犬帅气狗披风",
            "金毛萨摩耶防寒斗篷",
        ):
            ok, reason = frp.passes_subject_gate(bad_title, prod)
            self.assertFalse(ok, f"Expected reject for {bad_title}, got {reason}")

        ok_good, reason = frp.passes_subject_gate("猫咪小型犬羊羔绒保暖斗篷新年红披风魔术贴", prod)
        self.assertTrue(ok_good, reason)

    def test_home1_and_xiaohongshu8_mutual_exclusion(self) -> None:
        home1 = self.products["home-1"]
        self.assertFalse(frp.passes_subject_gate("门缝密封条门底缝隙密封条防风条", home1)[0])
        self.assertTrue(frp.passes_subject_gate("可折叠镂空桌面收纳筐PP储物篮2个装", home1)[0])

        xhs8 = self.products["xiaohongshu-8"]
        self.assertFalse(frp.passes_subject_gate("磁吸护腕垫记忆棉鼠标垫办公", xhs8)[0])
        self.assertTrue(frp.passes_subject_gate("复古胶卷风PU挂绳零钱卡包多卡位拉链短夹", xhs8)[0])

    def test_explicit_core_noun_and_reject_nouns(self) -> None:
        custom = {
            "id": "custom-1",
            "name": "便携不锈钢茶漏滤网",
            "coreNoun": "茶漏",
            "mustRejectNouns": ["茶壶"],
            "sourcingKeywords": ["304茶漏"],
        }
        self.assertFalse(frp.passes_subject_gate("陶瓷功夫茶壶茶具套装", custom)[0])
        self.assertTrue(frp.passes_subject_gate("304不锈钢细密茶漏滤茶器", custom)[0])

    def test_quality_bonus_cannot_override_failed_gate(self) -> None:
        prod = self.products["home-8"]
        cand = frp.PhotoCandidate(
            provider="1688",
            title="加厚铝箔保温饭盒袋",
            image_url="https://cbu01.alicdn.com/img/ibank/huge.jpg",
            source_url="https://detail.1688.com/offer/99.html",
            query="包饺子器 压模",
            width=800,
            height=800,
            price="5.0",
        )
        frp.score_candidate(cand, prod)
        self.assertFalse(cand.gate_passed)
        self.assertLess(cand.score, 0)

    def test_teaser_price_deprioritized(self) -> None:
        prod = self.products["home-7"]
        teaser = frp.PhotoCandidate(
            provider="1688",
            title="V型硬毛缝隙清洁刷3支装",
            image_url="https://cbu01.alicdn.com/img/ibank/t.jpg",
            source_url="https://detail.1688.com/offer/10.html",
            query="V型缝隙清洁刷",
            price="0.2",
        )
        normal = frp.PhotoCandidate(
            provider="1688",
            title="V型硬毛缝隙清洁刷3支装",
            image_url="https://cbu01.alicdn.com/img/ibank/n.jpg",
            source_url="https://detail.1688.com/offer/11.html",
            query="V型缝隙清洁刷",
            price="3.2",
        )
        frp.score_candidate(teaser, prod)
        frp.score_candidate(normal, prod)
        self.assertTrue(teaser.is_teaser)
        self.assertFalse(normal.is_teaser)
        self.assertGreater(normal.score, teaser.score)

    def test_default_collect_data_files_excludes_archive(self) -> None:
        default_files = frp.collect_data_files(include_archive=False)
        self.assertEqual(default_files, [frp.TRENDS_PATH])

        with_archive = frp.collect_data_files(include_archive=True)
        self.assertIn(frp.TRENDS_PATH, with_archive)
        self.assertTrue(any("archive" in str(p) for p in with_archive))

    def test_archive_json_never_mutated_and_images_isolated(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            trends = root / "trends.json"
            arch_dir = root / "archive"
            arch_dir.mkdir()
            arch_file = arch_dir / "2026-12-20.json"
            orig_payload = {
                "products": [
                    {
                        "id": "home-1",
                        "name": "门缝挡风密封条",
                        "image": "./images/products/home-1.jpg",
                        "imageSourceUrl": "https://detail.1688.com/offer/123.html",
                        "sourcingKeywords": ["门缝挡风密封条"],
                    }
                ]
            }
            orig_text = json.dumps(orig_payload, ensure_ascii=False, indent=2)
            arch_file.write_text(orig_text, encoding="utf-8")
            trends.write_text(orig_text, encoding="utf-8")

            img_root = root / "img_out"
            args = mock.Mock(
                only=None,
                limit=0,
                candidate_index=0,
                force=True,
                dry_run=True,
                source="1688",
                delay=0,
                quality=78,
                max_dim=800,
            )
            fake_cand = frp.PhotoCandidate(
                provider="1688",
                title="门缝挡风密封条门底条",
                image_url="https://cbu01.alicdn.com/img/ibank/x.jpg",
                source_url="https://detail.1688.com/offer/456.html",
                query="门缝挡风密封条",
                price="3.0",
                text_score=12.0,
                score=14.5,
                gate_passed=True,
            )
            with mock.patch.object(frp, "ROOT", root), mock.patch.object(
                frp, "find_ranked_candidates", return_value=[fake_cand]
            ):
                frp._process_dataset(
                    arch_file,
                    is_archive=True,
                    img_dir=img_root / "2026-12-20",
                    custom_out=False,
                    args=args,
                    now_str="2026-12-22 10:00",
                )
            self.assertEqual(arch_file.read_text(encoding="utf-8"), orig_text)

    def test_strict_cache_validation(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "home-1.jpg"
            p.write_bytes(b"x" * 7000)
            manifest = {"home-1": "新商品名"}
            sidecar_bad = {
                "home-1": {
                    "name": "新商品名",
                    "verifiedName": "旧商品名",
                    "imageSourceUrl": "https://detail.1688.com/offer/1.html",
                    "imageConfidence": "high",
                }
            }
            self.assertFalse(
                frp.is_existing_cache_valid(
                    "home-1", "新商品名", "https://detail.1688.com/offer/1.html", p, manifest, sidecar_bad
                )
            )
            sidecar_flagged = {
                "home-1": {
                    "verifiedName": "新商品名",
                    "imageSourceUrl": "https://detail.1688.com/offer/1.html",
                    "imageConfidence": "flagged",
                }
            }
            self.assertFalse(
                frp.is_existing_cache_valid(
                    "home-1", "新商品名", "https://detail.1688.com/offer/1.html", p, manifest, sidecar_flagged
                )
            )
            sidecar_url_mismatch = {
                "home-1": {
                    "verifiedName": "新商品名",
                    "imageSourceUrl": "https://detail.1688.com/offer/2.html",
                    "imageConfidence": "high",
                }
            }
            self.assertFalse(
                frp.is_existing_cache_valid(
                    "home-1", "新商品名", "https://detail.1688.com/offer/1.html", p, manifest, sidecar_url_mismatch
                )
            )
            sidecar_ok = {
                "home-1": {
                    "verifiedName": "新商品名",
                    "imageSourceUrl": "https://detail.1688.com/offer/1.html",
                    "imageConfidence": "high",
                }
            }
            self.assertTrue(
                frp.is_existing_cache_valid(
                    "home-1", "新商品名", "https://detail.1688.com/offer/1.html", p, manifest, sidecar_ok
                )
            )

    def test_probe_1688_supply_purity_and_dropship_hints(self) -> None:
        ldjson = {
            "@graph": [
                {
                    "@type": "ItemList",
                    "itemListElement": [
                        {"item": {"name": "毫不相关的手机壳批发", "offers": {"price": "9.9"}}},
                        {"item": {"name": "毫不相关的蓝牙耳机", "offers": {"price": "19.9"}}},
                        {"item": {"name": "毫不相关的笔记本", "offers": {"price": "29.9"}}},
                        {"item": {"name": "PP包饺子器压模一件代发", "offers": {"price": "4.2"}}},
                        {"item": {"name": "手动饺子压模现货48小时发货", "offers": {"price": "5.0"}}},
                    ],
                }
            ]
        }
        fake_html = "<html>" + (" " * 2500) + f'<script type="application/ld+json">{json.dumps(ldjson, ensure_ascii=False)}</script></html>'

        class _Resp:
            def __init__(self, body: str) -> None:
                self._body = body.encode("utf-8")

            def read(self) -> bytes:
                return self._body

            def __enter__(self) -> "_Resp":
                return self

            def __exit__(self, *args: object) -> None:
                return None

        with mock.patch("urllib.request.urlopen", return_value=_Resp(fake_html)):
            res = frp.probe_1688_supply("包饺子器 压模")
        self.assertTrue(res["ok"])
        self.assertEqual(res["matchedCount"], 2)
        self.assertEqual(res["dropshipHintCount"], 2)
        self.assertEqual(res["priceConfidence"], "low")
        self.assertIsNone(res["medianPrice"])

    def test_dropship_wording_in_calendar_and_scoring(self) -> None:
        self.assertEqual(collect_signals._classify_peak_phase(40, 12, 55), "提前测款期")
        self.assertNotIn("备货", " ".join(p["phase"] for p in collect_signals.get_active_season_peaks()))

        supply_low = {
            "ok": True,
            "sampleCount": 30,
            "matchedCount": 2,
            "dropshipHintCount": 2,
            "priceConfidence": "low",
            "medianPrice": None,
        }
        pts, note, sane_med = helium_enrich._score_1688_supply(self.products["home-8"], supply_low)
        self.assertIsNone(sane_med)
        self.assertIn("样本偏少", note)
        self.assertIn("代发", note)
        self.assertLessEqual(pts, 20)

    def test_archive_2026_12_20_xhs8_url_restored(self) -> None:
        arch = json.loads((frp.ARCHIVE_DIR / "2026-12-20.json").read_text(encoding="utf-8"))
        xhs8 = next(p for p in arch["products"] if p["id"] == "xiaohongshu-8")
        self.assertEqual(xhs8["imageSourceUrl"], "https://detail.1688.com/offer/1006902634693.html")


if __name__ == "__main__":
    unittest.main(verbosity=2)
