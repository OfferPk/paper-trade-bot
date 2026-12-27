"""ChatGPT 2026-12-25 01:56 diagnostic: scout-volume bucket,
score calibration INSUFFICIENT_DATA, event attribution — shadow
sirf, koi qaida (80+/scout gate/friction/checklist) nahi badalta."""
import unittest
from datetime import datetime, timezone

from paper_trade_bot.dream import (
    DreamScore, build_scout_volume_rejected_record,
    market_event_attribution, score_calibration_report)

NOW = datetime(2026, 12, 25, 1, 56, tzinfo=timezone.utc)
CONFIG = {"fees": {"buy_pct": 0.1, "sell_pct": 0.1, "slippage_pct": 0.05},
          "dream": {"min_score": 80, "scout_volume_min": 2.0,
                    "friction_logger": {}}}


def score(symbol="RIVERUSDT", total=85.45, eligible=False,
          reasons=None, vol=1.582):
    return DreamScore(
        symbol=symbol, kind="scout", tier="scout", price=1.2595,
        regime="trending", total=total, layers={}, layer_max={},
        eligible=eligible,
        reasons=reasons if reasons is not None
        else ["scout shart: volume 2 guna se kam, eligible nahi"],
        entry=1.2595, stop=1.20, target=1.35, risk_reward=1.5,
        profit_cost_multiple=10, friction_r=0.064,
        friction_breakdown={"stop_distance_pct": 4.691,
                            "spread_pct": None, "spread_note": "data nahi",
                            "slippage_r": 0.021, "total_cost_pct": 0.3,
                            "friction_r": 0.064, "max_friction_r": 0.2},
        volume_ratio_value=vol, candle_open_time_ms=999000)


class TestChatGPT0156(unittest.TestCase):
    def test_scout_bucket_record(self):
        rec = build_scout_volume_rejected_record(score(), CONFIG, NOW)
        self.assertEqual(rec["bucket"], "SCOUT_VOLUME_REJECTED_80_PLUS")
        self.assertEqual(rec["required_volume_ratio"], 2.0)
        self.assertEqual(rec["observed_volume_ratio"], 1.582)
        self.assertEqual(rec["horizons"], {"1": None, "4": None, "24": None})
        self.assertEqual(rec["review_thresholds"]["first_review"], 100)
        self.assertEqual(rec["review_thresholds"]["min_weeks"], 8)

    def test_bucket_only_80plus_scout_blocked(self):
        self.assertIsNone(build_scout_volume_rejected_record(
            score(total=79.9), CONFIG, NOW))
        self.assertIsNone(build_scout_volume_rejected_record(
            score(eligible=True, reasons=[]), CONFIG, NOW))
        self.assertIsNone(build_scout_volume_rejected_record(
            score(reasons=["friction zyada"]), CONFIG, NOW))

    def test_calibration_insufficient_never_zero(self):
        report = score_calibration_report([])
        for bucket in ("90+", "85-89", "80-84", "70-79", "60-69", "60-"):
            self.assertEqual(report[bucket]["stage"], "INSUFFICIENT_DATA")
            self.assertIsNone(report[bucket]["net_expectancy_r"])

    def test_calibration_dedupe_and_stage(self):
        recs = [{"signal_id": f"S{i}:1", "score_bucket": "80-84",
                 "status": "resolved", "net_r": 1.0 if i % 2 else -0.5}
                for i in range(30)]
        recs.append(dict(recs[0]))  # duplicate signal, ginti nahi
        recs.append({"signal_id": "X:1", "score_bucket": "80-84",
                     "status": "tracking", "net_r": 5.0})
        report = score_calibration_report(recs)
        self.assertEqual(report["80-84"]["resolved_independent"], 30)
        self.assertEqual(report["80-84"]["stage"], "initial_signal")
        self.assertEqual(report["80-84"]["profit_factor"], 2.0)

    def test_event_attribution_correlated_one_event(self):
        recs = [{"signal_id": f"{s}:999", "event_id": "scan:999",
                 "symbol": s} for s in ("ETHUSDT", "SOLUSDT", "XRPUSDT")]
        recs.append(dict(recs[0]))
        out = market_event_attribution(recs)
        self.assertEqual(out["unique_signals"], 3)
        self.assertEqual(out["unique_market_events"], 1)
        self.assertEqual(len(out["events"][0]["symbols"]), 3)


if __name__ == "__main__":
    unittest.main()
