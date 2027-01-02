import copy
import unittest

from paper_trade_bot.effective_score_gate_reconciliation import (
    effective_score_gate_reconciliation)

BASE = {
    "signal_id": "s1", "event_id": "e1", "symbol": "OILUSDT",
    "timestamp": "2027-01-02T08:58:00+05:00", "raw_score": 88.40,
    "score_components": {"trend": 25, "momentum": 20},
    "regime": "trending", "cap_reason": "shadow_cap",
    "effective_score": 79.00, "macro_state": "bearish_0_of_2",
    "macro_source_timestamp": "2027-01-02T08:00:00+05:00",
    "friction_r": 0.138, "scout_volume_ratio": 1.2,
    "volume_baseline": 1000.0,
    "volume_baseline_timestamp": "2027-01-02T08:00:00+05:00",
    "gates": {"macro": "FAIL", "scout_volume": "FAIL"},
    "final_rejection_reason": "capped_below_80",
    "config_version": "v1", "counterfactual_status": "PENDING",
    "data_quality_status": "OK",
}


def rec(**kw):
    r = copy.deepcopy(BASE)
    r.update(kw)
    return r


class EffectiveScoreGateReconciliationTest(unittest.TestCase):
    def test_raw_never_overwritten_and_capped_category(self):
        out = effective_score_gate_reconciliation([BASE])
        c = out["candidates"][0]
        self.assertEqual(c["raw_score"], 88.40)
        self.assertEqual(c["effective_score"], 79.00)
        self.assertEqual(c["category"], "raw_80plus_capped_below_80")
        self.assertIsNone(c["execution"])

    def test_input_not_mutated(self):
        rows = [rec()]
        snapshot = copy.deepcopy(rows)
        effective_score_gate_reconciliation(rows)
        self.assertEqual(rows, snapshot)

    def test_exactly_80_effective_passes_score_comparison(self):
        out = effective_score_gate_reconciliation(
            [rec(effective_score=80, gates={"macro": "FAIL"})])
        self.assertEqual(out["candidates"][0]["category"],
                         "effective_80plus_macro_fail")

    def test_below_raw_80_excluded_no_rounding(self):
        out = effective_score_gate_reconciliation([rec(raw_score=79.99)])
        self.assertEqual(out["below_raw_80_excluded"], 1)
        self.assertEqual(out["candidates"], [])

    def test_friction_exact_unrounded(self):
        out = effective_score_gate_reconciliation(
            [rec(effective_score=85, friction_r=0.2000001, gates={})])
        c = out["candidates"][0]
        self.assertEqual(c["gates"]["friction"], "FAIL")
        self.assertEqual(c["category"], "effective_80plus_friction_fail")

    def test_multiple_gates_one_event(self):
        rows = [rec(effective_score=85),
                rec(signal_id="s2", effective_score=86)]
        out = effective_score_gate_reconciliation(rows)
        self.assertEqual(out["independent_events"], 1)
        self.assertEqual(
            out["category_independent_events"]["multiple_gates_fail"], 1)
        self.assertEqual(out["candidates"][0]["failed_gates"],
                         ["macro", "scout_volume"])

    def test_all_gates_pass_dry_run_only(self):
        out = effective_score_gate_reconciliation(
            [rec(effective_score=90, gates={"macro": "PASS"})])
        self.assertEqual(out["candidates"][0]["category"],
                         "all_gates_pass_dry_run_only")

    def test_future_macro_and_baseline_excluded(self):
        out = effective_score_gate_reconciliation([rec(
            macro_source_timestamp="2027-01-02T09:00:00+05:00")])
        self.assertTrue(out["candidates"][0]["future_macro_data_excluded"])
        self.assertEqual(out["independent_events"], 0)

    def test_duplicate_signal_skipped(self):
        out = effective_score_gate_reconciliation([rec(), rec()])
        self.assertEqual(out["duplicates_skipped"], 1)
        self.assertEqual(len(out["candidates"]), 1)

    def test_no_fill_pnl_none_and_incomplete_pending(self):
        out = effective_score_gate_reconciliation([
            rec(counterfactual_status="NO_FILL", counterfactual_pnl=5.0),
            rec(signal_id="s2", event_id="e2",
                counterfactual_status="RESOLVED", counterfactual_pnl=1.0,
                candle_complete=False)])
        self.assertIsNone(out["candidates"][0]["counterfactual_pnl"])
        self.assertEqual(out["candidates"][1]["counterfactual_status"],
                         "PENDING")
        self.assertIsNone(out["candidates"][1]["counterfactual_pnl"])

    def test_deterministic_rerun_and_mismatch_count(self):
        a = effective_score_gate_reconciliation(
            [rec()], existing_audit={"s1": ["macro"]})
        b = effective_score_gate_reconciliation(
            [rec()], existing_audit={"s1": ["macro"]})
        self.assertEqual(a["result_hash"], b["result_hash"])
        self.assertEqual(a["unexplained_reconciliation_mismatches"], 1)

    def test_verdict_tiers_and_no_gate_change(self):
        rows = [rec(signal_id=f"s{i}", event_id=f"e{i}")
                for i in range(50)]
        out = effective_score_gate_reconciliation(rows)
        self.assertEqual(out["verdict"], "RESEARCH_READY")
        self.assertFalse(out["gate_change_allowed"])
        self.assertEqual(out["qaida_tabdeeli"], "NONE")
        small = effective_score_gate_reconciliation([rec()])
        self.assertEqual(small["verdict"], "DATA_INSUFFICIENT")


if __name__ == "__main__":
    unittest.main()
