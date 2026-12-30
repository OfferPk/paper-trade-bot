import copy
import unittest

from paper_trade_bot.macro_gate_bottleneck_point_in_time_replay import (
    macro_gate_bottleneck_point_in_time_replay)


def rec(cid="zec", event="e1", macro_ts="2026-12-29T20:57:00+05:00",
        btc="fail", eth="fail", decision="REJECTED", horizon=None):
    row = {
        "signal_id": "s-" + cid, "event_id": event, "symbol": "ZECUSDT",
        "direction": "long", "original_score": 96.40,
        "signal_timestamp": "2026-12-29T20:57:00+05:00",
        "macro_data_timestamp": macro_ts,
        "btc_compass_status": btc, "eth_compass_status": eth,
        "macro_decision": decision, "rejection_trace": "macro 0/2",
        "gate_config_hash": "cfg", "strategy_version": "v1",
        "scout_volume_status": "failed", "friction_status": "passed",
        "choppy_status": "passed", "primary_rejection_reason": "macro",
        "all_rejection_reasons": ["macro", "scout_volume"],
    }
    if horizon:
        row["horizon_results"] = horizon
    return row


class MacroGateBottleneckReplayTests(unittest.TestCase):
    def test_reproduced_rejection_counterfactual_only(self):
        out = macro_gate_bottleneck_point_in_time_replay([rec()])
        row = out["candidates"][0]
        self.assertEqual(row["replay_status"], "REPRODUCED")
        self.assertFalse(row["quarantined"])
        self.assertIsNone(row["execution"])
        self.assertFalse(row["missed_profit"])
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")
        self.assertFalse(out["gate_change_allowed"])
        self.assertEqual(out["qaida_tabdeeli"], "NONE")

    def test_mismatch_quarantined(self):
        out = macro_gate_bottleneck_point_in_time_replay(
            [rec(btc="pass", eth="pass")])
        row = out["candidates"][0]
        self.assertEqual(row["replay_status"], "GATE_DECISION_MISMATCH")
        self.assertTrue(row["quarantined"])

    def test_future_macro_data_unresolved(self):
        out = macro_gate_bottleneck_point_in_time_replay(
            [rec(macro_ts="2026-12-29T21:57:00+05:00")])
        row = out["candidates"][0]
        self.assertTrue(row["future_macro_data_excluded"])
        self.assertEqual(row["replay_status"], "UNRESOLVED")
        self.assertIsNone(row["replayed_macro_decision"])

    def test_missing_compass_never_zero(self):
        row = rec()
        row["btc_compass_status"] = None
        out = macro_gate_bottleneck_point_in_time_replay([row])
        got = out["candidates"][0]
        self.assertIsNone(got["btc_compass_status"])
        self.assertIn("btc_compass_status", got["missing_fields"])
        self.assertEqual(got["replay_status"], "UNRESOLVED")

    def test_duplicate_and_same_event_once(self):
        out = macro_gate_bottleneck_point_in_time_replay(
            [rec("a"), rec("a"), rec("b")])
        self.assertEqual(out["duplicates_skipped"], 1)
        self.assertEqual(len(out["candidates"]), 2)
        self.assertEqual(out["independent_events"], 1)

    def test_limit_touch_not_fill_and_input_immutable(self):
        horizon = {h: {"status": "RESOLVED", "fill_status": "LIMIT_TOUCH",
                       "signal_movement_r": 0.5, "net_r": 0.4}
                   for h in ("1H", "4H", "24H")}
        rows = [rec(horizon=horizon)]
        snapshot = copy.deepcopy(rows)
        out = macro_gate_bottleneck_point_in_time_replay(rows)
        self.assertEqual(rows, snapshot)
        got = out["candidates"][0]["horizon_results"]["1H"]
        self.assertEqual(got["fill_status"], "FILL_UNVERIFIED")
        self.assertIsNone(got["net_r"])
        self.assertEqual(got["signal_movement_r"], 0.5)

    def test_hash_stable(self):
        a = macro_gate_bottleneck_point_in_time_replay([rec()])
        b = macro_gate_bottleneck_point_in_time_replay([rec()])
        self.assertEqual(a["candidates"][0]["record_hash"],
                         b["candidates"][0]["record_hash"])


if __name__ == "__main__":
    unittest.main()
