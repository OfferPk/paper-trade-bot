"""ChatGPT CEO 2027-01-02 04:58: macro rejection quality reconciliation."""
import copy
import unittest

from paper_trade_bot.macro_rejection_quality_reconciliation import (
    macro_rejection_quality_reconciliation as reconcile,
)


def cand(**over):
    base = {
        "signal_id": "s1", "event_id": "e1", "symbol": "OILUSDT",
        "timestamp": "2027-01-02T04:57:00+05:00",
        "btc_macro_state": "fail", "eth_macro_state": "fail",
        "btc_source_timestamp": "2027-01-02T04:00:00+05:00",
        "eth_source_timestamp": "2027-01-02T04:00:00+05:00",
        "score": 83.05, "direction": "long", "regime": "ranging",
        "friction_r": 0.184, "funding": 0.0, "scout_volume_ratio": 3.782,
        "macro_rejection_reason": "BTC/ETH macro filter fail",
        "other_gates": {"friction": "PASS", "scout_volume": "PASS"},
        "config_version": "v1", "data_quality_status": "OK",
        "horizon_results": {},
    }
    base.update(over)
    return base


class MacroRejectionQualityTest(unittest.TestCase):
    def test_macro_only_classification(self):
        r = reconcile([cand()])
        self.assertEqual(r["candidates"][0]["classification"], "MACRO_ONLY")
        self.assertEqual(r["macro_only_events"], 1)

    def test_multi_gate_classification(self):
        r = reconcile([cand(other_gates={"friction": "FAIL"})])
        self.assertEqual(r["candidates"][0]["classification"], "MULTI_GATE")
        self.assertEqual(r["candidates"][0]["other_failed_gates"], ["friction"])

    def test_future_macro_data_quarantined(self):
        r = reconcile([cand(btc_source_timestamp="2027-01-02T05:00:00+05:00",
                            eth_source_timestamp="2027-01-02T05:00:00+05:00")])
        self.assertTrue(r["candidates"][0]["quarantined"])
        self.assertEqual(r["independent_events"], 0)

    def test_source_timestamp_mismatch_quarantined(self):
        r = reconcile([cand(eth_source_timestamp="2027-01-02T03:00:00+05:00")])
        self.assertTrue(r["candidates"][0]["source_timestamp_mismatch"])
        self.assertTrue(r["candidates"][0]["quarantined"])

    def test_duplicate_signal_skipped_and_event_counted_once(self):
        r = reconcile([cand(), cand(), cand(signal_id="s2")])
        self.assertEqual(r["duplicates_skipped"], 1)
        self.assertEqual(r["independent_events"], 1)

    def test_no_fill_and_data_gap_have_no_pnl(self):
        horizons = {
            "1H": {"status": "RESOLVED", "fill_status": "NO_FILL",
                   "gross_result": 5.0},
            "4H": {"status": "DATA_GAP", "fill_status": None},
            "24H": {"status": "PENDING", "fill_status": None},
        }
        r = reconcile([cand(horizon_results=horizons)])
        h = r["candidates"][0]["horizon_results"]
        self.assertIsNone(h["1H"]["net_result"])
        self.assertIsNone(h["1H"]["gross_result"])
        self.assertIsNone(h["4H"]["net_result"])
        self.assertEqual(h["24H"]["status"], "PENDING")

    def test_incomplete_candle_stays_pending(self):
        horizons = {"24H": {"status": "RESOLVED", "fill_status": "FILLED",
                            "candle_complete": False, "gross_result": 1.0,
                            "fees": 0.1, "slippage": 0.1, "funding_cost": 0.0}}
        r = reconcile([cand(horizon_results=horizons)])
        self.assertEqual(
            r["candidates"][0]["horizon_results"]["24H"]["status"], "PENDING")

    def test_net_is_gross_minus_costs_once(self):
        horizons = {"1H": {"status": "RESOLVED", "fill_status": "FILLED",
                           "gross_result": 1.0, "fees": 0.1,
                           "slippage": 0.05, "funding_cost": 0.01}}
        r = reconcile([cand(horizon_results=horizons)])
        h = r["candidates"][0]["horizon_results"]["1H"]
        self.assertAlmostEqual(h["net_result"], 0.84)
        self.assertEqual(h["gross_result"], 1.0)

    def test_missing_cost_keeps_net_none(self):
        horizons = {"1H": {"status": "RESOLVED", "fill_status": "FILLED",
                           "gross_result": 1.0, "fees": None,
                           "slippage": 0.05, "funding_cost": 0.0}}
        r = reconcile([cand(horizon_results=horizons)])
        self.assertIsNone(r["candidates"][0]["horizon_results"]["1H"]["net_result"])

    def test_verdict_tiers_and_completeness(self):
        many = [cand(signal_id=f"s{i}", event_id=f"e{i}") for i in range(50)]
        self.assertEqual(reconcile(many)["verdict"], "RESEARCH_READY")
        self.assertEqual(reconcile(many[:25])["verdict"], "EXPLORATORY_ONLY")
        incomplete = [cand(score=None, funding=None, regime=None)]
        self.assertEqual(reconcile(incomplete)["verdict"], "DATA_INSUFFICIENT")

    def test_deterministic_and_input_immutable(self):
        rows = [cand()]
        snapshot = copy.deepcopy(rows)
        a, b = reconcile(rows), reconcile(rows)
        self.assertEqual(a["result_hash"], b["result_hash"])
        self.assertEqual(rows, snapshot)
        self.assertFalse(a["gate_change_allowed"])
        self.assertEqual(a["qaida_tabdeeli"], "NONE")

    def test_config_version_archive_not_overwritten(self):
        prior = {"v1": "oldhash"}
        r = reconcile([cand(config_version="v2")], prior_results=prior)
        self.assertEqual(r["config_archive"]["v1"], "oldhash")
        self.assertIn("v2", r["config_archive"])
        self.assertEqual(prior, {"v1": "oldhash"})


if __name__ == "__main__":
    unittest.main()
