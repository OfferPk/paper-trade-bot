import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from paper_trade_bot.friction_rejection_audit import (
    friction_rejection_audit, friction_rejection_record)


def eva(**kw):
    base = {"signal_id": "eva-1", "event_id": "ev-1", "symbol": "EVAUSDT",
            "timestamp": "2026-12-26T19:58:38+00:00", "regime": "ranging",
            "raw_score": 90.25, "effective_score": 90.25,
            "estimated_friction_r": 0.292, "fee_r": 0.194,
            "slippage_r": 0.097, "spread_r": None, "funding_r": 0.001,
            "cost_model_version": "v1",
            "rejection_reasons": ["friction"]}
    base.update(kw)
    return base


class FrictionRejectionAuditTest(unittest.TestCase):
    def test_eva_rejected_no_execution_rule_unchanged(self):
        r = friction_rejection_record(eva())
        self.assertEqual(r["gate_result"], "REJECTED")
        self.assertEqual(r["execution"], "NONE")
        self.assertFalse(r["execution_performed"])
        self.assertFalse(r["rule_changed"])
        self.assertEqual(r["counterfactual"]["status"], "PENDING")
        self.assertEqual(r["counterfactual"]["net_r"],
                         {"1h": None, "4h": None, "24h": None})

    def test_missing_cost_is_data_gap_not_zero(self):
        r = friction_rejection_record(eva())  # spread_r None
        self.assertEqual(r["cost_reconciliation"], "DATA_GAP")
        self.assertIsNone(r["component_sum_r"])
        self.assertIsNone(r["cost_components_r"]["spread_r"])

    def test_reconciled_when_components_sum(self):
        r = friction_rejection_record(eva(spread_r=0.0))
        self.assertEqual(r["cost_reconciliation"], "RECONCILED")

    def test_mismatch_flagged_no_double_count(self):
        r = friction_rejection_record(eva(spread_r=0.05))
        self.assertEqual(r["cost_reconciliation"], "MISMATCH")

    def test_input_immutable_and_version_kept(self):
        sig = eva()
        before = copy.deepcopy(sig)
        r = friction_rejection_record(sig)
        self.assertEqual(sig, before)
        self.assertEqual(r["cost_model_version"], "v1")
        self.assertIsNone(r["observed_costs_r"])

    def test_duplicate_signal_counted_once_insufficient(self):
        a = friction_rejection_audit([eva(), eva()])
        self.assertEqual(a["record_count"], 1)
        self.assertEqual(a["verdict"], "INSUFFICIENT_DATA")
        self.assertEqual(a["data_gap"], 1)

    def test_qone_dry_run_separate_record(self):
        qone = eva(signal_id="qone-1", event_id="ev-2", symbol="QONEUSDT",
                   raw_score=89.40, estimated_friction_r=0.10,
                   gate_result="DRY_RUN_PASS", rejection_reasons=[])
        a = friction_rejection_audit([eva(), qone])
        self.assertEqual(a["record_count"], 2)
        self.assertEqual(a["independent_event_count"], 2)
        self.assertEqual(a["records"][1]["gate_result"], "DRY_RUN_PASS")
        self.assertFalse(a["execution_performed"])


if __name__ == "__main__":
    unittest.main()
