"""ChatGPT 2026-12-25 03:56 diagnostic: volume sub-bands, gate
attribution, signal/event ginti alag — shadow sirf, qaida barqarar."""
import unittest
from datetime import datetime, timezone

from paper_trade_bot.dream import (
    DreamScore, build_scout_volume_rejected_record,
    gate_attribution_matrix, signal_event_counts, volume_sub_band)

NOW = datetime(2026, 12, 25, 3, 56, tzinfo=timezone.utc)
CONFIG = {"fees": {"buy_pct": 0.1, "sell_pct": 0.1, "slippage_pct": 0.05},
          "dream": {"min_score": 80, "scout_volume_min": 2.0,
                    "friction_logger": {}}}


def score(vol=1.552):
    return DreamScore(
        symbol="HYPEUSDT", kind="scout", tier="scout", price=69.54,
        regime="choppy", total=84.53, layers={}, layer_max={},
        eligible=False,
        reasons=["scout shart: volume 2 guna se kam, eligible nahi",
                 "regime choppy — no-trade"],
        entry=69.54, stop=68.3, target=71.4, risk_reward=1.5,
        profit_cost_multiple=10, friction_r=0.17,
        friction_breakdown={"stop_distance_pct": 1.763,
                            "spread_pct": None, "spread_note": "data nahi",
                            "slippage_r": 0.057, "total_cost_pct": 0.3,
                            "friction_r": 0.17, "max_friction_r": 0.2},
        volume_ratio_value=vol, candle_open_time_ms=999000)


class TestChatGPT0356(unittest.TestCase):
    def test_sub_bands(self):
        self.assertEqual(volume_sub_band(0.289), "A_<0.5")
        self.assertEqual(volume_sub_band(0.901), "B_0.5-0.99")
        self.assertEqual(volume_sub_band(1.2), "C_1.0-1.49")
        self.assertEqual(volume_sub_band(1.552), "D_1.5-<2.0")
        self.assertEqual(volume_sub_band(2.0), "2+_gate_pass")
        self.assertIsNone(volume_sub_band(None))

    def test_record_sub_band_and_all_reasons(self):
        rec = build_scout_volume_rejected_record(score(), CONFIG, NOW)
        self.assertEqual(rec["volume_sub_band"], "D_1.5-<2.0")
        self.assertEqual(rec["primary_rejection_reason"], "scout_volume")
        self.assertEqual(set(rec["all_rejection_reasons"]),
                         {"scout_volume", "choppy"})

    def test_matrix_one_signal_one_rejection(self):
        rec = build_scout_volume_rejected_record(score(), CONFIG, NOW)
        out = gate_attribution_matrix([rec, dict(rec)])
        self.assertEqual(out["unique_rejected_signals"], 1)
        self.assertEqual(out["primary_rejection_counts"],
                         {"scout_volume": 1})
        self.assertEqual(
            out["all_rejection_reason_counts"]["multiple_gate"], 1)
        # duplicate 1/2 = 50% bad, natija mana
        self.assertFalse(out["strategy_conclusion_allowed"])

    def test_signal_event_counts_separate(self):
        recs = [{"signal_id": f"{s}:999", "event_id": "scan:999",
                 "symbol": s, "recorded_at": NOW.isoformat(),
                 "rejection_reason": "scout_volume"}
                for s in ("HYPEUSDT", "RIVERUSDT", "KASUSDT")]
        out = signal_event_counts(recs, completed_trades=1)
        self.assertEqual(out["signal_count"], 3)
        self.assertEqual(out["unique_event_count"], 1)
        self.assertEqual(out["rejection_count"], 3)
        self.assertEqual(out["completed_trade_count"], 1)


if __name__ == "__main__":
    unittest.main()
