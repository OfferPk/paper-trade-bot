import copy
import unittest

from paper_trade_bot.volume_gate_opportunity_cost_attribution import (
    audit_records, resolve, summarize)


def rec(**over):
    base = {
        "signal_id": "s1", "event_id": "e1",
        "signal_timestamp": 1000, "candle_close_timestamp": 1000,
        "symbol": "AAAUSDT", "direction": "long", "timeframe": "15m",
        "volume_ratio": 1.4, "volume_baseline": 1000.0,
        "volume_gate_version": "v1",
        "primary_rejection_reason": "volume>=3",
        "all_rejection_reasons": ["volume>=3"],
        "counterfactual_fill_status": "PENDING",
        "resolver_version": "v1", "data_quality_status": "OK",
        "candle_complete": True,
    }
    base.update(over)
    return base


class VolumeGateOpportunityCostTest(unittest.TestCase):
    def test_duplicate_episode_not_double_counted(self):
        audit = audit_records([rec(), rec(signal_id="s2"),
                               rec(signal_id="s1")])
        self.assertEqual(audit["duplicates_skipped"], 1)
        self.assertEqual(summarize(audit)["independent_events"], 1)

    def test_lookahead_candle_rejected(self):
        row = audit_records([rec(candle_close_timestamp=1001)])["rows"][0]
        self.assertIn("LOOKAHEAD_CANDLE_AFTER_SIGNAL", row["errors"])

    def test_incomplete_candle_rejected(self):
        row = audit_records([rec(candle_complete=False)])["rows"][0]
        self.assertIn("INCOMPLETE_CANDLE", row["errors"])

    def test_limit_touch_not_fill(self):
        row = audit_records([rec(counterfactual_fill_status="RESOLVED",
                                 limit_touched=True, fill_verified=False,
                                 hypothetical_net_r=1.0)])["rows"][0]
        self.assertIn("LIMIT_TOUCH_NOT_FILL", row["errors"])
        self.assertIsNone(row["hypothetical_net_r"])

    def test_unverified_fill_no_pnl(self):
        row = audit_records([rec(counterfactual_fill_status="FILL_UNVERIFIED",
                                 hypothetical_net_r=0.5)])["rows"][0]
        self.assertIn("PNL_WITHOUT_VERIFIED_FILL", row["errors"])
        self.assertIsNone(row["hypothetical_net_r"])

    def test_costs_not_double_counted(self):
        ok = audit_records([rec(spread_r=0.01, slippage_r=0.02, fees_r=0.03,
                                total_cost_r=0.06)])["rows"][0]
        self.assertTrue(ok["valid"])
        bad = audit_records([rec(spread_r=0.01, slippage_r=0.02, fees_r=0.03,
                                 total_cost_r=0.12)])["rows"][0]
        self.assertIn("COST_DOUBLE_COUNT_OR_MISMATCH", bad["errors"])

    def test_missing_data_is_data_gap_not_zero(self):
        row = audit_records([rec(counterfactual_fill_status="RESOLVED",
                                 fill_verified=True, hypothetical_net_r=0.0,
                                 market_data_missing=True)])["rows"][0]
        self.assertEqual(row["data_quality_status"], "DATA_GAP")
        self.assertIsNone(row["hypothetical_net_r"])

    def test_resolver_idempotent(self):
        rows = audit_records([rec()])["rows"]
        res = {("s1", "1H"): {"status": "RESOLVED", "net_r": 0.4}}
        once = resolve(rows, res)
        twice = resolve(once, {("s1", "1H"): {"status": "RESOLVED",
                                             "net_r": 9.9}})
        self.assertEqual(twice[0]["horizons"]["1H"]["net_r"], 0.4)

    def test_horizons_separate_not_independent_events(self):
        audit = audit_records([rec(horizons={
            "1H": {"status": "RESOLVED", "net_r": 0.2},
            "4H": {"status": "PENDING"},
            "24H": {"status": "RESOLVED", "net_r": -0.1}})])
        summary = summarize(audit)
        self.assertEqual(summary["independent_events"], 1)
        self.assertEqual(summary["verdict"], "INSUFFICIENT_DATA")
        self.assertFalse(summary["gate_relaxation_evidence"])

    def test_input_immutable(self):
        original = [rec()]
        snapshot = copy.deepcopy(original)
        audit_records(original)
        self.assertEqual(original, snapshot)


if __name__ == "__main__":
    unittest.main()
