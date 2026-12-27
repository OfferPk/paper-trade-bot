"""ChatGPT 2026-12-25 05:56 diagnostic: IDDR, append-only snapshot,
gate counterfactual export. Sirf diagnostic; koi qaida nahi badalta."""
import unittest
from datetime import datetime, timezone

from paper_trade_bot.dream import (
    DreamScore, build_scout_volume_rejected_record,
    diagnostic_snapshot_record, gate_counterfactual_export_rows,
    intraday_daily_divergence)

CONFIG = {"fees": {"buy_pct": 0.1, "sell_pct": 0.1,
                   "slippage_pct": 0.05},
          "dream": {"min_score": 80, "scout_volume_min": 2.0,
                    "max_stop_distance_pct": 3.5}}
NOW = datetime(2026, 12, 25, 5, 56, tzinfo=timezone.utc)


def scan(asset, bullish=1, checklist=0):
    return {"scan_id": "s1", "scan_ts": "2026-12-25T05:56+05:00",
            "asset": asset, "intraday_macro_bullish": bullish,
            "daily_trend_pass": 0, "daily_support_pass": 0,
            "daily_confirmation_pass": 0, "daily_stop_pass": 0,
            "daily_fomo_pass": 0,
            "daily_checklist_pass": checklist}


class ChatGpt0556Tests(unittest.TestCase):
    def test_iddr_paanchon_fail_100(self):
        out = intraday_daily_divergence(
            [scan(a) for a in ("BTC", "ETH", "SOL", "BNB", "XRP")])
        self.assertEqual(out["valid_scans"], 5)
        self.assertEqual(out["iddr_pct"], 100.0)
        self.assertEqual(
            out["daily_failure_composition_pct"]["trend"], 100.0)
        self.assertEqual(out["stage"], "descriptive_only")

    def test_iddr_invalid_scan_bahar(self):
        bad = scan("BTC")
        bad["scan_ts"] = None
        out = intraday_daily_divergence([scan("ETH"), bad])
        self.assertEqual(out["valid_scans"], 1)
        self.assertEqual(out["invalid_scans"], 1)

    def test_snapshot_entry_se_pehle_candle_invalid(self):
        trade = {"symbol": "AEROUSDT",
                 "opened_at": "2026-12-25T04:57:15+05:00",
                 "entry": 0.4010, "entry_fill": 0.4012005,
                 "stop": 0.391082, "target": 0.415877,
                 "intended_risk": 0.098902,
                 "actual_risk": 0.068378, "quantity": 6.15673439,
                 "entry_fee": 0.00247}
        snap = diagnostic_snapshot_record(
            trade, "2026-12-25T05:56:00+05:00",
            last_closed_5m_ts="2026-12-25T04:55:00+05:00",
            mark_price=0.4026, mfe_r=0.1, mae_r=0.2)
        self.assertFalse(snap["valid"])
        self.assertTrue(snap["append_only"])
        self.assertFalse(snap["independent_trade"])
        self.assertIsNone(snap["spread_bps"])
        self.assertIsNotNone(snap["unrealized_net_r"])

    def test_gate_export_completeness(self):
        rec = {"recorded_at": NOW.isoformat(), "event_id": "scan:1",
               "signal_id": "MONUSDT:1", "symbol": "MONUSDT",
               "score": 87.7, "score_bucket": "85-89",
               "primary_rejection_reason": "scout_volume",
               "all_rejection_reasons": ["scout_volume"],
               "observed_volume_ratio": 0.83,
               "horizons": {"1": None, "4": None, "24": None}}
        out = gate_counterfactual_export_rows([rec])
        self.assertEqual(out["data_completeness_pct"], 100.0)
        self.assertTrue(out["performance_conclusion_allowed"])
        self.assertEqual(
            out["rows"][0]["counterfactual_1h_status"], "PENDING")
        self.assertFalse(out["rows"][0]["candle_touch_is_fill"])

    def test_scout_record_counterfactual_fields(self):
        score = DreamScore(
            symbol="MONUSDT", kind="scout", price=0.0090,
            regime="trending", total=87.70, eligible=False,
            reasons=["scout shart: volume 2 guna se kam"],
            volume_ratio_value=0.834,
            friction_breakdown={"stop_distance_pct": 2.898,
                                "friction_r": 0.104},
            candle_open_time_ms=1766700000000)
        rec = build_scout_volume_rejected_record(score, CONFIG, NOW)
        self.assertEqual(rec["counterfactual_24h_status"], "PENDING")
        self.assertEqual(rec["scout_threshold"], 2.0)
        self.assertFalse(rec["candle_touch_is_fill"])
        self.assertIsNone(rec["hypothetical_net_r"])


if __name__ == "__main__":
    unittest.main()
