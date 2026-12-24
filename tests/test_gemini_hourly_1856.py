"""Gemini hourly 2026-12-24 18:56 PKT suggestions (teeno agents).

Friction gate 0.20R barqarar; sirf decomposition, pullback shadow
logger, rejected counterfactual aur shadow score cap. Live
1,000 USDT qawaid is file se nahi badaltay.
"""
import json
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from paper_trade_bot.dream import (
    DreamScore, build_pullback_shadow_record,
    build_rejected_counterfactual, evaluate_counterfactual,
    evaluate_pullback_shadow, friction_decomposition,
    macro_direction, shadow_capped_score)

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "config.json").read_text())
NOW = datetime(2026, 12, 24, 18, 56, tzinfo=timezone(timedelta(hours=5)))


def make_score(**kw):
    base = dict(symbol="LINKUSDT", kind="core", price=7.903,
                regime="choppy", total=93.0, eligible=False,
                entry=7.903, stop=7.80, target=8.06,
                friction_r=0.24, atr_value=0.0687,
                shadow_capped_score=75.0,
                friction_breakdown=friction_decomposition(
                    7.903, 0.103, CONFIG),
                reasons=["friction 0.24R hai — reject"])
    base.update(kw)
    return DreamScore(**base)


class FrictionDecompositionTests(unittest.TestCase):
    def test_hison_ka_jod_kul_cost(self):
        fb = friction_decomposition(100.0, 1.25, CONFIG)
        self.assertAlmostEqual(fb["fee_pct_roundtrip"], 0.2)
        self.assertAlmostEqual(fb["slippage_pct_roundtrip"], 0.1)
        self.assertAlmostEqual(fb["total_cost_pct"], 0.3)
        self.assertAlmostEqual(fb["fee_r"] + fb["slippage_r"],
                               fb["friction_r"], places=3)

    def test_spread_data_nahi_andaza_nahi(self):
        fb = friction_decomposition(100.0, 1.25, CONFIG)
        self.assertIsNone(fb["spread_pct"])

    def test_gate_barqarar_aur_breakeven(self):
        fb = friction_decomposition(100.0, 1.25, CONFIG)
        self.assertEqual(fb["max_friction_r"], 0.20)
        self.assertAlmostEqual(fb["friction_r"], 0.24, places=2)
        # (1+0.24)/2.5 = 49.6% (Agent 2 ka hisaab)
        self.assertAlmostEqual(
            fb["breakeven_win_rate_pct_at_min_rr"], 49.6, places=1)

    def test_tight_stop_friction_barhata_hai(self):
        tight = friction_decomposition(100.0, 0.94, CONFIG)
        wide = friction_decomposition(100.0, 2.0, CONFIG)
        self.assertGreater(tight["friction_r"], wide["friction_r"])
        self.assertLessEqual(wide["friction_r"], 0.20)


class ShadowCapTests(unittest.TestCase):
    def test_choppy_93_cap_75(self):
        capped, reasons = shadow_capped_score(93.0, "choppy", 1.8, CONFIG)
        self.assertEqual(capped, 75.0)
        self.assertTrue(reasons)

    def test_low_volume_cap_79(self):
        capped, _ = shadow_capped_score(91.0, "trending", 0.55, CONFIG)
        self.assertEqual(capped, 79.0)

    def test_clean_setup_cap_nahi(self):
        capped, reasons = shadow_capped_score(85.0, "trending", 1.6, CONFIG)
        self.assertEqual(capped, 85.0)
        self.assertEqual(reasons, [])


class PullbackShadowTests(unittest.TestCase):
    def test_record_limit_aur_fill_threshold(self):
        rec = build_pullback_shadow_record(make_score(), CONFIG, NOW)
        self.assertIsNotNone(rec)
        self.assertAlmostEqual(rec["limit_price"],
                               7.903 - 0.5 * 0.0687, places=6)
        self.assertLess(rec["fill_threshold"], rec["limit_price"])
        self.assertEqual(rec["status"], "tracking")

    def test_80_se_kam_ya_gate_pass_record_nahi(self):
        self.assertIsNone(build_pullback_shadow_record(
            make_score(total=77.0), CONFIG, NOW))
        self.assertIsNone(build_pullback_shadow_record(
            make_score(friction_r=0.15), CONFIG, NOW))

    def test_wick_touch_fill_nahi_sakht_shart(self):
        rec = build_pullback_shadow_record(make_score(), CONFIG, NOW)
        # low limit ko chhoota hai lekin 0.05% neechay nahi jata
        candles = [{"at": NOW + timedelta(minutes=30),
                    "high": 7.95, "low": rec["limit_price"],
                    "close": 7.92}]
        evaluate_pullback_shadow(rec, candles)
        self.assertIsNone(rec["filled_at"])

    def test_fill_ke_baad_target_would_win(self):
        rec = build_pullback_shadow_record(make_score(), CONFIG, NOW)
        candles = [
            {"at": NOW + timedelta(minutes=30), "high": 7.90,
             "low": rec["fill_threshold"] - 0.001, "close": 7.88},
            {"at": NOW + timedelta(hours=3), "high": rec["target"] + 0.01,
             "low": 7.90, "close": rec["target"]}]
        evaluate_pullback_shadow(rec, candles)
        self.assertEqual(rec["outcome"], "would_win")

    def test_2_ghantay_no_fill_expired(self):
        rec = build_pullback_shadow_record(make_score(), CONFIG, NOW)
        candles = [{"at": NOW + timedelta(hours=3), "high": 8.0,
                    "low": 7.95, "close": 7.99}]
        evaluate_pullback_shadow(rec, candles)
        self.assertEqual(rec["outcome"], "no_fill")


class CounterfactualTests(unittest.TestCase):
    def test_80plus_rejected_record(self):
        rec = build_rejected_counterfactual(make_score(), CONFIG, NOW)
        self.assertEqual(set(rec["horizons"]), {"1", "4", "24"})
        self.assertEqual(rec["shadow_capped_score"], 75.0)

    def test_eligible_ya_kam_score_record_nahi(self):
        self.assertIsNone(build_rejected_counterfactual(
            make_score(eligible=True), CONFIG, NOW))
        self.assertIsNone(build_rejected_counterfactual(
            make_score(total=70.0), CONFIG, NOW))

    def test_horizon_move_ginti(self):
        rec = build_rejected_counterfactual(make_score(), CONFIG, NOW)
        evaluate_counterfactual(rec, 7.903 * 1.02,
                                NOW + timedelta(hours=1))
        self.assertAlmostEqual(rec["horizons"]["1"]["move_pct"], 2.0)
        self.assertIsNone(rec["horizons"]["4"])
        evaluate_counterfactual(rec, 7.903, NOW + timedelta(hours=25))
        self.assertEqual(rec["status"], "resolved")


class MacroLabelTests(unittest.TestCase):
    def test_label_intraday_daily_alag(self):
        macro = macro_direction({}, CONFIG)
        self.assertIn("intraday", macro["label"])
        self.assertIn("daily", macro["label"])


if __name__ == "__main__":
    unittest.main()
