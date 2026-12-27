"""ChatGPT 2026-12-25 07:56 diagnostic: capacity scenarios, scout
cohort, shadow loss decomposition. Koi qaida nahi badalta."""
import unittest
from datetime import datetime, timezone

from paper_trade_bot.dream import (
    DreamScore, build_capacity_blocked_counterfactual,
    capacity_evidence_summary, scout_volume_cohort_report)
from paper_trade_bot.leverage import (
    daily_loss_audit, shadow_loss_decomposition_rows)

CONFIG = {"fees": {"buy_pct": 0.1, "sell_pct": 0.1,
                   "slippage_pct": 0.05},
          "dream": {"min_score": 80, "scout_volume_min": 2.0},
          "leverage_experiment": {"daily_loss_limit_pct": 20.0}}
NOW = datetime(2026, 12, 25, 7, 56, tzinfo=timezone.utc)


class ChatGpt0756Tests(unittest.TestCase):
    def test_capacity_record_teen_scenarios(self):
        score = DreamScore(
            symbol="XRPUSDT", kind="core", price=0.8165,
            regime="trending", total=82.20, eligible=True,
            entry=0.8165, stop=0.8037, target=0.8357,
            volume_ratio_value=0.397,
            friction_breakdown={"stop_distance_pct": 1.573},
            candle_open_time_ms=1766700000000)
        rec = build_capacity_blocked_counterfactual(
            score, CONFIG, NOW, "AEROUSDT")
        self.assertEqual(rec["primary_block_reason"], "capacity_cap")
        self.assertEqual(rec["hypothetical_fill_status"], "PENDING")
        self.assertEqual(rec["outcome_24h_status"], "PENDING")
        self.assertFalse(rec["scenarios"]["C_capacity_opportunity_cost"]
                         ["simultaneous_execution_assumed"])
        self.assertFalse(rec["candle_touch_is_fill"])
        # capacity khaali ho to record nahi
        self.assertIsNone(build_capacity_blocked_counterfactual(
            score, CONFIG, NOW, None))

    def test_capacity_summary_duplicate_event_nahi_ginta(self):
        rec = {"event_id": "scan:1", "signal_id": "XRP:1",
               "status": "tracking"}
        out = capacity_evidence_summary([rec, dict(rec)])
        self.assertEqual(out["independent_events"], 1)
        self.assertEqual(out["stage"], "INSUFFICIENT_DATA")
        self.assertFalse(out["actual_account_pnl"])

    def test_scout_cohort_delta_bina_data_none(self):
        rejected = [{"event_id": "scan:1", "signal_id": "XLM:1",
                     "observed_volume_ratio": 0.633,
                     "status": "tracking"}]
        out = scout_volume_cohort_report(rejected, [])
        self.assertEqual(out["sub_bands"]["B_0.5-0.99"]
                         ["independent_events"], 1)
        self.assertIsNone(out["delta_e_net_r"])
        self.assertFalse(out["gate_change_allowed"])

    def test_loss_decomposition_overshoot(self):
        sleeve = {"leverage": 100, "initial_capital": 10.0,
                  "closed_trades": [{
                      "symbol": "BTCUSDT", "signal_id": "BTC:1",
                      "opened_at": "2026-12-25T01:00:00+05:00",
                      "exit_at": "2026-12-25T02:00:00+05:00",
                      "entry": 100.0, "exit": 99.0,
                      "pnl": -2.148, "gross_pnl_before_costs": -2.0,
                      "costs": {"entry_fee": 0.05, "exit_fee": 0.05,
                                "slippage_cost": 0.04,
                                "funding_cost": 0.008,
                                "total_cost": 0.148},
                      "exit_reason": "stop_loss",
                      "mfe_price_r": 0.5, "giveback_r": 1.5}]}
        rows = shadow_loss_decomposition_rows(sleeve, CONFIG)
        self.assertEqual(rows[0]["limit_overshoot_usdt"], 0.148)
        self.assertEqual(rows[0]["fees_usdt"], 0.1)
        self.assertEqual(rows[0]["data_quality_status"], "OK")
        audit = daily_loss_audit(sleeve, CONFIG)
        self.assertTrue(audit["gross_limit_unchanged"])
        self.assertFalse(audit["merge_into_live_account"])


if __name__ == "__main__":
    unittest.main()
