import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from paper_trade_bot.blocked_80plus_counterfactual_reconciliation import (
    reconcile_blocked_80plus,
)

UNI = {"signal_id": "uni1", "event_id": "ev-uni", "symbol": "UNIUSDT",
       "direction": "long", "score": 93.80, "gate_config_hash": "g1",
       "primary_rejection_reason": "macro",
       "all_rejection_reasons": ["macro", "scout_volume"],
       "macro_status": "FAIL", "scout_volume_ratio": 0.953,
       "signal_timestamp": "2026-12-29T14:57:00+05:00",
       "source_candle_timestamp": "2026-12-29T14:00:00+05:00",
       "counterfactual_status": "PENDING"}
ALGO = {"signal_id": "algo1", "event_id": "ev-algo", "symbol": "ALGOUSDT",
        "direction": "long", "score": 93.40, "gate_config_hash": "g1",
        "primary_rejection_reason": "scout_volume",
        "all_rejection_reasons": ["scout_volume"],
        "scout_volume_ratio": 1.632, "counterfactual_status": "NO_FILL",
        "hypothetical_pnl": 5.0}


class TestBlocked80Plus(unittest.TestCase):
    def test_uni_multi_gate_one_signal_one_event(self):
        out = reconcile_blocked_80plus([UNI])
        self.assertEqual(out["total_unique_80plus_signals"], 1)
        self.assertEqual(out["unique_independent_events"], 1)
        self.assertEqual(out["multi_gate_rejected"], 1)
        self.assertEqual(out["primary_rejection_counts"], {"macro": 1})
        self.assertEqual(out["all_rejection_counts_overlap"],
                         {"macro": 1, "scout_volume": 1})

    def test_algo_single_scout_label_and_no_fill_no_pnl(self):
        out = reconcile_blocked_80plus([ALGO])
        self.assertEqual(out["single_gate_rejected"], 1)
        self.assertIsNone(out["records"][0]["hypothetical_pnl"])
        self.assertEqual(out["status_breakdown"]["NO_FILL"], 1)

    def test_repeated_signals_same_event_not_duplicate_sample(self):
        again = dict(UNI, signal_id="uni2")
        out = reconcile_blocked_80plus([UNI, again])
        self.assertEqual(out["unique_independent_events"], 1)
        self.assertEqual(out["total_unique_80plus_signals"], 2)

    def test_original_immutable_and_input_not_mutated(self):
        src = copy.deepcopy(UNI)
        out = reconcile_blocked_80plus([src])
        self.assertEqual(src, UNI)
        self.assertEqual(out["records"][0]["score"], 93.80)
        self.assertFalse(out["gate_change_allowed"])

    def test_future_candle_rejected(self):
        bad = dict(UNI, source_candle_timestamp="2026-12-29T15:00:00+05:00")
        out = reconcile_blocked_80plus([bad])
        self.assertEqual(out["records"][0]["counterfactual_status"], "INVALID")

    def test_horizon_1h_resolved_4h_pending(self):
        rec = dict(UNI, horizons={"1H": "RESOLVED", "4H": "PENDING"})
        out = reconcile_blocked_80plus([rec])
        self.assertEqual(out["horizon_resolved_independent_events"]["1H"], 1)
        self.assertEqual(out["horizon_resolved_independent_events"]["4H"], 0)

    def test_verified_fill_only_carries_pnl(self):
        rec = dict(ALGO, counterfactual_status="RESOLVED",
                   fill_verified=True, hypothetical_pnl=1.25)
        out = reconcile_blocked_80plus([rec])
        self.assertEqual(out["records"][0]["hypothetical_pnl"], 1.25)
        unverified = dict(rec, fill_verified=False)
        out2 = reconcile_blocked_80plus([unverified])
        self.assertIsNone(out2["records"][0]["hypothetical_pnl"])

    def test_rerun_idempotent_and_insufficient_data(self):
        out = reconcile_blocked_80plus([UNI, ALGO, UNI, ALGO])
        self.assertEqual(out["total_unique_80plus_signals"], 2)
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")


if __name__ == "__main__":
    unittest.main()
