import unittest
from paper_trade_bot.diagnostics import (
    same_engine_stale_live_delta, sweep_breakdown, sweep_unseen_verdict)


class Claude0856(unittest.TestCase):
    def test_sweep_breakdown_month_coin_top5(self):
        trades = [
            {"symbol": "BTCUSDT", "pnl": 10.0,
             "opened_at": "2026-01-05T00:00:00+00:00"},
            {"symbol": "BTCUSDT", "pnl": -3.0,
             "opened_at": "2026-01-20T00:00:00+00:00"},
            {"symbol": "ETHUSDT", "pnl": 4.0,
             "opened_at": "2026-02-01T00:00:00+00:00"},
        ]
        r = sweep_breakdown(trades)
        self.assertEqual(r["closed"], 3)
        self.assertEqual(r["net_total"], 11.0)
        self.assertEqual(r["by_month"], {"2026-01": 7.0, "2026-02": 4.0})
        self.assertEqual(r["by_coin"], {"BTCUSDT": 7.0, "ETHUSDT": 4.0})
        self.assertEqual(r["net_without_top5"], 0.0)
        self.assertFalse(r["blocks_entry"])

    def test_sweep_verdict_rules_fixed_before_run(self):
        self.assertEqual(sweep_unseen_verdict(
            closed=99, net_r_lower_975=0.1,
            signal_minus_random_gross_r_lower=0.1)["verdict"],
            "INCONCLUSIVE")
        self.assertEqual(sweep_unseen_verdict(
            closed=150, net_r_lower_975=0.01,
            signal_minus_random_gross_r_lower=0.02)["verdict"],
            "PASS_CANDIDATE_ONLY")
        self.assertEqual(sweep_unseen_verdict(
            closed=150, net_r_lower_975=-0.01,
            signal_minus_random_gross_r_lower=0.02)["verdict"], "FAIL")
        self.assertFalse(sweep_unseen_verdict(
            closed=150, net_r_lower_975=0.01,
            signal_minus_random_gross_r_lower=0.02
        )["settings_retune_after_fail"])

    def test_same_engine_delta_no_exchange_mix(self):
        trade = {"symbol": "T", "opened_at": "2026-12-29T00:57:30+00:00",
                 "entry": 100.0, "stop": 98.0, "target": 103.0,
                 "pnl": 999.0, "actual_risk": 2.0, "quantity": 1.0}
        candles = [{"open_time": "2026-12-29T00:58:00+00:00",
                    "open": 100, "high": 104, "low": 99, "close": 103}]
        r = same_engine_stale_live_delta(
            trade, candles, slippage_pct=0, round_trip_cost_pct=0)
        # ledger pnl (999) istemal nahi hua; dono ek engine se barabar
        self.assertEqual(r["R_stale_same_engine"], 1.5)
        self.assertEqual(r["R_live_same_engine"], 1.5)
        self.assertEqual(r["delta_same_engine"], 0.0)
        self.assertTrue(r["same_candles_same_engine"])

    def test_same_engine_data_gap(self):
        trade = {"symbol": "T", "opened_at": "2026-12-29T00:57:30+00:00",
                 "entry": 100.0, "stop": 98.0, "target": 103.0,
                 "actual_risk": 2.0, "quantity": 1.0}
        r = same_engine_stale_live_delta(trade, [])
        self.assertEqual(r["exit_reason"], "data_gap")
        self.assertIsNone(r["delta_same_engine"])


if __name__ == "__main__":
    unittest.main()
