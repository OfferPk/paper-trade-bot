import copy
import unittest

from paper_trade_bot.delayed_signal_and_macro_rejection_integrity import (
    delayed_signal_and_macro_rejection_integrity)


def delayed(symbol="ETHUSDT", status="open", ticker_ts="2026-12-29T19:57:07+05:00"):
    return {
        "signal_id": "d-" + symbol, "symbol": symbol, "direction": "short",
        "signal_candle_close_time": "2026-12-29T19:45:00+05:00",
        "signal_generated_time": "2026-12-29T19:45:05+05:00",
        "live_ticker_timestamp": ticker_ts,
        "live_ticker_source": "mexc ticker",
        "signal_price": 1550.00, "entry_price": 1552.03,
        "stop": 1561.172543, "target": 1533.744913,
        "entry_regime": "trending", "delay_reason": "scan_after_close",
        "status": status,
    }


def macro(cid="wfi", event="shock-1", macro_ts="2026-12-29T22:56:00+05:00",
          btc="fail", eth="fail", decision="REJECTED"):
    return {
        "signal_id": "m-" + cid, "event_id": event, "symbol": "WFIUSDT",
        "signal_timestamp": "2026-12-29T22:56:00+05:00",
        "macro_data_timestamp": macro_ts,
        "btc_compass_status": btc, "eth_compass_status": eth,
        "macro_decision": decision, "gate_config_hash": "cfg",
        "strategy_version": "v1", "btc_correlation": 0.91,
        "correlation_window": "30d",
        "correlation_timestamp": "2026-12-29T22:56:00+05:00",
    }


class DelayedSignalMacroIntegrityTests(unittest.TestCase):
    def test_delayed_open_excluded_from_ordinary_and_closed_metrics(self):
        out = delayed_signal_and_macro_rejection_integrity([delayed()], [])
        row = out["delayed_entries"][0]
        self.assertEqual(row["bucket"], "delayed_signal_research")
        self.assertFalse(row["in_ordinary_backtest_bucket"])
        self.assertFalse(row["in_win_rate_expectancy_pf"])
        self.assertTrue(row["excluded_from_closed_metrics"])
        self.assertTrue(row["entry_record_complete"])
        self.assertAlmostEqual(row["entry_vs_signal_price_diff"], 2.03)
        self.assertIsNone(out["execution"])
        self.assertEqual(out["qaida_tabdeeli"], "NONE")
        self.assertFalse(out["gate_change_allowed"])

    def test_missing_ticker_timestamp_record_incomplete_not_zero(self):
        out = delayed_signal_and_macro_rejection_integrity(
            [delayed(ticker_ts=None)], [])
        row = out["delayed_entries"][0]
        self.assertFalse(row["entry_record_complete"])
        self.assertIn("live_ticker_timestamp", row["missing_fields"])
        self.assertIsNone(row["live_ticker_timestamp"])

    def test_macro_rejection_reproduced_and_same_shock_one_event(self):
        rows = [macro(cid=str(i)) for i in range(9)]
        out = delayed_signal_and_macro_rejection_integrity([], rows)
        self.assertTrue(all(r["replay_status"] == "REPRODUCED"
                            for r in out["macro_candidates"]))
        self.assertEqual(out["independent_events"], 1)
        self.assertFalse(out["macro_candidates"][0]
                         ["correlation_is_hard_gate"])
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")

    def test_macro_mismatch_quarantined(self):
        out = delayed_signal_and_macro_rejection_integrity(
            [], [macro(btc="pass", eth="pass")])
        row = out["macro_candidates"][0]
        self.assertEqual(row["replay_status"], "GATE_DECISION_MISMATCH")
        self.assertTrue(row["quarantined"])

    def test_future_or_missing_macro_data_insufficient(self):
        out = delayed_signal_and_macro_rejection_integrity(
            [], [macro(macro_ts="2026-12-29T23:56:00+05:00"),
                 macro(cid="x", btc=None)])
        self.assertTrue(out["macro_candidates"][0]
                        ["future_macro_data_excluded"])
        self.assertEqual(out["macro_candidates"][0]["replay_status"],
                         "DATA_INSUFFICIENT")
        self.assertEqual(out["macro_candidates"][1]["replay_status"],
                         "DATA_INSUFFICIENT")

    def test_duplicate_signal_counted_once_input_immutable(self):
        rows = [macro(), macro()]
        snapshot = copy.deepcopy(rows)
        out = delayed_signal_and_macro_rejection_integrity([], rows)
        self.assertEqual(len(out["macro_candidates"]), 1)
        self.assertEqual(out["duplicate_signal_ids_skipped"], 1)
        self.assertEqual(rows, snapshot)
        self.assertTrue(out["macro_candidates"][0]["record_hash"])

    def test_closed_delayed_still_not_ordinary_bucket(self):
        out = delayed_signal_and_macro_rejection_integrity(
            [delayed(status="closed")], [macro()])
        row = out["delayed_entries"][0]
        self.assertFalse(row["in_ordinary_backtest_bucket"])
        self.assertFalse(row["excluded_from_closed_metrics"])
        self.assertEqual(out["data_completeness"], 1.0)
        self.assertEqual(out["event_clustering_accuracy"], 1.0)


if __name__ == "__main__":
    unittest.main()
