import copy
import unittest

from paper_trade_bot.volume_gate_opportunity_cost_attribution import (
    audit_records, reconcile)
from tests.test_volume_gate_opportunity_cost_attribution import rec


class VolumeGateReconcileTest(unittest.TestCase):
    def test_episode_signals_one_independent_event(self):
        audit = audit_records([rec(), rec(signal_id="s2"),
                               rec(signal_id="s3", event_id="e2")])
        out = reconcile(audit)
        self.assertEqual(out["signals"], 3)
        self.assertEqual(out["independent_events"], 2)
        self.assertEqual(out["multi_signal_episodes"], 1)

    def test_status_counts_on_independent_events(self):
        audit = audit_records([
            rec(counterfactual_fill_status="NO_FILL"),
            rec(signal_id="s2", event_id="e2",
                counterfactual_fill_status="RESOLVED", fill_verified=True,
                hypothetical_net_r=0.5),
            rec(signal_id="s3", event_id="e3", market_data_missing=True),
            rec(signal_id="s4", event_id="e4")])
        counts = reconcile(audit)["status_counts_independent"]
        self.assertEqual(counts, {"NO_FILL": 1, "PENDING": 1,
                                  "DATA_GAP": 1, "RESOLVED": 1})

    def test_chronological_oos_split_no_shuffle(self):
        audit = audit_records([
            rec(signal_timestamp=100, candle_close_timestamp=100),
            rec(signal_id="s2", event_id="e2", signal_timestamp=200,
                candle_close_timestamp=200),
            rec(signal_id="s3", event_id="e3", signal_timestamp=300,
                candle_close_timestamp=300)])
        out = reconcile(audit, oos_start_timestamp=250)
        self.assertEqual((out["development_events"], out["oos_events"]), (2, 1))
        self.assertTrue(out["oos_untouched"])

    def test_missing_timestamp_blocks_acceptance(self):
        audit = audit_records([rec(signal_timestamp=None)])
        out = reconcile(audit, oos_start_timestamp=250)
        self.assertEqual(out["events_missing_timestamp"], ["e1"])
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")

    def test_breakdown_missing_regime_unknown_not_guessed(self):
        audit = audit_records([rec(regime="ranging"),
                               rec(signal_id="s2", event_id="e2",
                                   symbol="BBBUSDT")])
        out = reconcile(audit)
        self.assertEqual(out["by_regime"], {"ranging": 1, "UNKNOWN": 1})
        self.assertEqual(out["by_symbol"]["BBBUSDT"], 1)
        self.assertEqual(out["by_timeframe"], {"15m": 2})

    def test_insufficient_sample_no_performance_conclusion(self):
        audit = audit_records([rec(counterfactual_fill_status="RESOLVED",
                                   fill_verified=True,
                                   hypothetical_net_r=2.0)])
        out = reconcile(audit, oos_start_timestamp=2000)
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")
        self.assertIsNone(out["net_expectancy_r"])
        self.assertIsNone(out["profit_factor"])
        self.assertFalse(out["gate_relaxation_evidence"])

    def test_input_immutable(self):
        audit = audit_records([rec(), rec(signal_id="s2", event_id="e2")])
        snapshot = copy.deepcopy(audit)
        reconcile(audit, oos_start_timestamp=1500)
        self.assertEqual(audit, snapshot)


if __name__ == "__main__":
    unittest.main()
