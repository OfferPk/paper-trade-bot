import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from paper_trade_bot.blocked_80plus_gate_intersection_audit import (
    gate_intersection_audit)


def rec(sid, macro, ratio, reasons, **kw):
    base = {"signal_id": sid, "event_id": "ev-" + sid, "symbol": sid + "USDT",
            "direction": "long", "score": 86.60, "gate_config_hash": "g1",
            "primary_rejection_reason": reasons[0] if reasons else None,
            "all_rejection_reasons": reasons, "macro_status": macro,
            "scout_volume_ratio": ratio,
            "signal_timestamp": "2026-12-29T16:57:00+05:00",
            "source_candle_timestamp": "2026-12-29T16:00:00+05:00",
            "counterfactual_status": "PENDING"}
    base.update(kw)
    return base


BEON = rec("beon", "FAIL", 1.16, ["macro", "scout_volume", "friction"])
PUMP = rec("pump", "FAIL", 1.056, ["macro", "scout_volume", "funding"])
FNON = rec("fnon", "FAIL", 0.894, ["macro", "scout_volume"])


class TestGateIntersection(unittest.TestCase):
    def test_today_three_effective_all_group_a(self):
        out = gate_intersection_audit([BEON, PUMP, FNON])
        self.assertEqual(out["groups"]["A"]["signals"], 3)
        self.assertEqual(out["groups"]["A"]["independent_events"], 3)
        self.assertEqual(out["groups"]["A"]["verdict"], "INSUFFICIENT_DATA")

    def test_groups_b_c_d_e(self):
        rows = [rec("b", "FAIL", 2.5, ["macro"]),
                rec("c", "PASS", 1.0, ["scout_volume"]),
                rec("d", "PASS", 2.5, ["friction"]),
                rec("e", "PASS", 2.5, [])]
        out = gate_intersection_audit(rows)
        for name in "BCDE":
            self.assertEqual(out["groups"][name]["signals"], 1, name)

    def test_unknown_macro_or_ratio_is_data_gap_not_guess(self):
        out = gate_intersection_audit(
            [rec("x", None, None, []), rec("y", "PASS", None, [])])
        self.assertEqual(out["data_gap_group_signals"], 2)
        self.assertFalse(out["completeness_ok"])

    def test_duplicate_signal_and_rerun_idempotent(self):
        once = gate_intersection_audit([BEON])
        twice = gate_intersection_audit([BEON, dict(BEON)])
        self.assertEqual(once["total_unique_80plus_signals"], 1)
        self.assertEqual(twice["total_unique_80plus_signals"], 1)
        self.assertEqual(once["groups"], twice["groups"])

    def test_same_event_horizons_not_independent(self):
        row = rec("h", "FAIL", 1.0, ["macro", "scout_volume"],
                  counterfactual_status="RESOLVED",
                  horizons={"1H": "RESOLVED", "4H": "RESOLVED",
                            "24H": "RESOLVED"})
        out = gate_intersection_audit([row])
        self.assertEqual(out["unique_independent_events"], 1)
        self.assertEqual(
            out["groups"]["A"]["horizon_resolved_independent_events"],
            {"1H": 1, "4H": 1, "24H": 1})

    def test_no_fill_no_pnl_and_future_candle_invalid(self):
        rows = [rec("n", "FAIL", 1.0, ["macro", "scout_volume"],
                    counterfactual_status="NO_FILL", hypothetical_pnl=9.0),
                rec("f", "FAIL", 1.0, ["macro", "scout_volume"],
                    source_candle_timestamp="2026-12-29T17:00:00+05:00")]
        out = gate_intersection_audit(rows)
        self.assertEqual(
            out["groups"]["A"]["hypothetical_pnl_verified_only"], [])
        self.assertIn("future_candle:f", out["issues"])

    def test_input_immutable_and_no_gate_change(self):
        rows = [copy.deepcopy(BEON)]
        snapshot = copy.deepcopy(rows)
        out = gate_intersection_audit(rows)
        self.assertEqual(rows, snapshot)
        self.assertEqual(out["execution"], "NONE")
        self.assertFalse(out["gate_change_allowed"])
        self.assertEqual(out["qaida_tabdeeli"], "NONE")
        self.assertIsNone(out["event_clustering_accuracy"])

    def test_completeness_full_records(self):
        out = gate_intersection_audit([BEON, PUMP, FNON])
        self.assertEqual(out["completeness"], 1.0)
        self.assertTrue(out["completeness_ok"])


if __name__ == "__main__":
    unittest.main()
