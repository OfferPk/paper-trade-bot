"""Claude 2026-12-25 06:56 diagnostic: scout raw fields + 2+
control group, gross/net daily-loss log (gross hadd barqarar),
giveback record. Koi qaida nahi badalta."""
import unittest
from datetime import datetime, timedelta, timezone

from paper_trade_bot.dream import (DreamScore,
                                   build_scout_volume_control_record,
                                   build_scout_volume_rejected_record,
                                   giveback_record,
                                   scout_volume_bucket_counts)
from paper_trade_bot.leverage import daily_loss_diagnostic
from tests.test_claude_adaptive_2256 import CONFIG

PKT = timezone(timedelta(hours=5))
NOW = datetime(2026, 12, 25, 6, 56, tzinfo=PKT)


def make_score(vol, eligible=False):
    return DreamScore(
        symbol="AEROUSDT", kind="scout", tier="candidate", price=0.405,
        regime="trending", total=85.5, eligible=eligible,
        layers={"trend": 25, "momentum": 20, "volume": 9,
                "structure": 16, "volatility": 15},
        layer_max={"trend": 25, "momentum": 20, "volume": 18,
                   "structure": 22, "volatility": 15},
        reasons=["scout shart: volume 2 guna se kam, eligible nahi"]
        if vol < 2 else [],
        volume_ratio_value=vol, volume_current=994.0,
        volume_avg20=1000.0,
        friction_breakdown={"stop_distance_pct": 2.39,
                            "spread_pct": None},
        candle_open_time_ms=1766625600000)


class TestClaude0656(unittest.TestCase):
    def test_scout_rejected_raw_fields(self):
        rec = build_scout_volume_rejected_record(
            make_score(0.994), CONFIG, NOW)
        raw = rec["raw_signal"]
        self.assertEqual(raw["volume_current"], 994.0)
        self.assertEqual(raw["volume_avg20"], 1000.0)
        self.assertEqual(raw["score_layers"]["trend"], 25)
        self.assertIsNone(raw["spread_pct"])  # data nahi, andaza nahi
        self.assertEqual(raw["gate_results"]["block_reasons"],
                         ["scout_volume"])

    def test_control_2plus_capacity_blocked_bhi(self):
        # eligible False (capacity-blocked jaisa) phir bhi control
        rec = build_scout_volume_control_record(
            make_score(2.5, eligible=False), CONFIG, NOW)
        self.assertEqual(rec["bucket"], "SCOUT_VOLUME_CONTROL_2PLUS")
        self.assertEqual(rec["volume_group"], "2+")
        self.assertIsNone(build_scout_volume_control_record(
            make_score(1.5), CONFIG, NOW))

    def test_bucket_counts_resolved_data_gap(self):
        ch = {"scout_volume_rejected_log": [
                  {"status": "resolved"}, {"status": "tracking",
                                           "data_gap": True}],
              "scout_volume_control_log": [{"status": "tracking"}]}
        counts = scout_volume_bucket_counts(ch)
        self.assertEqual(
            counts["scout_volume_rejected_log"],
            {"records": 2, "resolved": 1, "data_gap": 1})
        self.assertEqual(counts["scout_volume_control_log"]["records"], 1)

    def test_daily_loss_gross_net_overshoot(self):
        sleeve = {"initial_capital": 10.0, "closed_trades": [
            {"pnl": -1.5, "exit_at": "2026-12-25T01:00:00+05:00"},
            {"pnl": 0.3049, "exit_at": "2026-12-25T02:00:00+05:00"},
            {"pnl": -0.648, "exit_at": "2026-12-25T06:24:00+05:00"}]}
        d = daily_loss_diagnostic(sleeve, CONFIG, "2026-12-25")
        self.assertAlmostEqual(d["gross_loss"], 2.148)
        self.assertAlmostEqual(d["net_pnl"], -1.8431)
        self.assertTrue(d["limit_hit"])  # gross hadd, net se nahi
        self.assertAlmostEqual(d["overshoot"], 0.148)
        self.assertEqual(d["limit_hit_at"],
                         "2026-12-25T06:24:00+05:00")

    def test_giveback_record(self):
        trade = {"entry_fill": 0.4012005, "stop": 0.391082,
                 "mfe_r_v2": 0.9882, "mfe_at": "2026-12-25T06:49+05:00"}
        g = giveback_record(trade, 0.405)
        self.assertEqual(g["mfe_price_r"], 0.9882)
        self.assertAlmostEqual(g["exit_price_r"], 0.3754, places=3)
        self.assertAlmostEqual(g["giveback_r"],
                               0.9882 - g["exit_price_r"], places=4)


if __name__ == "__main__":
    unittest.main()
