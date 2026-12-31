import copy, os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from paper_trade_bot.blocked_80plus_gate_intersection_audit import (
    scout_volume_near_threshold_integrity_audit_v1 as audit)

def rec(sid, ratio, **kw):
    base = {"signal_id": sid, "symbol": sid.upper() + "USDT",
            "signal_timestamp": "2026-12-31T03:02:00+05:00",
            "source_candle_timestamp": "2026-12-31T02:00:00+05:00",
            "candle_complete": True, "volume": ratio * 1000.0,
            "reference_volume": 1000.0, "volume_ratio": ratio,
            "other_gates_pass": True, "gate_config_version": "g1"}
    base.update(kw); return base

class TestNearThreshold(unittest.TestCase):
    def test_uni_1986_fail_near_threshold(self):
        out = audit([rec("uni", 1.986)])
        row = out["records"][0]
        self.assertEqual(row["scout_gate_decision"], "FAIL")
        self.assertFalse(row["overall_eligible"])
        self.assertEqual(row["band"], "near_threshold_below_2x")
        self.assertAlmostEqual(row["raw_volume_ratio"], 1.986)

    def test_exact_2000_pass_if_other_gates_pass(self):
        out = audit([rec("a", 2.000)])
        self.assertEqual(out["records"][0]["scout_gate_decision"], "PASS")
        self.assertTrue(out["records"][0]["overall_eligible"])
        out2 = audit([rec("b", 2.0, other_gates_pass=False)])
        self.assertFalse(out2["records"][0]["overall_eligible"])

    def test_qone_0874_fail(self):
        out = audit([rec("qone", 0.874)])
        self.assertEqual(out["records"][0]["scout_gate_decision"], "FAIL")
        self.assertEqual(out["records"][0]["band"], "below_2x")

    def test_incomplete_candle_rejected(self):
        out = audit([rec("a", 3.0, candle_complete=False)])
        row = out["records"][0]
        self.assertEqual(row["status"], "INVALID")
        self.assertEqual(row["scout_gate_decision"], "REJECT_INVALID_INPUT")
        self.assertFalse(row["overall_eligible"])

    def test_rounded_200_raw_below_fail(self):
        out = audit([rec("a", 1.996, displayed_volume_ratio=2.00)])
        row = out["records"][0]
        self.assertEqual(row["displayed_volume_ratio"], 2.00)
        self.assertEqual(row["scout_gate_decision"], "FAIL")

    def test_duplicate_no_duplicate_record_idempotent(self):
        a = audit([rec("uni", 1.986)])
        b = audit([rec("uni", 1.986), rec("uni", 1.986)])
        self.assertEqual(a["records"], b["records"])
        self.assertEqual(b["duplicate_signals_ignored"], 1)

    def test_config_mismatch_explicit_warning(self):
        out = audit([rec("a", 1.986), rec("b", 2.1, gate_config_version="g2")])
        self.assertEqual(out["config_status"], "CONFIG_MISMATCH")
        self.assertIn("CONFIG_MISMATCH", out["issues"])
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")

    def test_dry_run_no_ledger_mutation_immutable(self):
        rows = [rec("uni", 1.986), rec("qone", 0.874)]
        snap = copy.deepcopy(rows)
        out = audit(rows)
        self.assertEqual(rows, snap)
        self.assertFalse(out["ledger_mutation"])
        self.assertEqual(out["execution"], "NONE")
        self.assertFalse(out["gate_change_allowed"])
        self.assertEqual(out["qaida_tabdeeli"], "NONE")
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")

if __name__ == "__main__":
    unittest.main()
