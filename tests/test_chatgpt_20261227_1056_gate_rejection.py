import unittest
from paper_trade_bot.gate_rejection_counterfactual_audit import (
    gate_rejection_counterfactual_audit, gate_rejection_record,
    open_shadow_position_integrity)

BASE = dict(signal_id="s1", symbol="PIEVERSEUSDT", direction="long",
            timestamp="2026-12-27T05:57:00+00:00", score=82.60,
            raw_score=82.60, effective_score=82.60, regime="trending",
            gate_config_hash="h1", gate_result="PASSED",
            all_rejection_reasons=[], friction_r=0.11,
            spread_r=0.01, slippage_r=0.02, entry_fee_r=0.04,
            exit_fee_r=0.04, other_cost_r=0.0,
            scout_volume_ratio=4.219, cost_model_version="v1")


def rejected(sid, symbol, raw, eff, friction, vol, reasons):
    return dict(BASE, signal_id=sid, symbol=symbol, score=raw,
                raw_score=raw, effective_score=eff,
                gate_result="REJECTED", friction_r=friction,
                spread_r=None, scout_volume_ratio=vol,
                all_rejection_reasons=reasons,
                primary_rejection_reason=reasons[0])


class GateRejectionAudit(unittest.TestCase):
    def test_today_80plus_reconciles(self):
        sigs = [BASE,
                rejected("s2", "OZOUSDT", 86.00, 86.00, 0.477, 1.061,
                         ["friction", "scout_volume"]),
                rejected("s3", "XEFUSDT", 82.00, 82.00, 0.348, 0.937,
                         ["friction", "scout_volume"]),
                rejected("s4", "BTCMTUSDT", 80.60, 80.60, 0.389, 1.004,
                         ["friction", "scout_volume"]),
                rejected("s5", "CTUSDT", 80.00, 79.00, 0.166, 0.229,
                         ["scout_volume", "shadow_cap"])]
        out = gate_rejection_counterfactual_audit(sigs)
        self.assertEqual(out["raw_80plus_count"], 5)
        self.assertEqual(out["effective_80plus_count"], 4)
        self.assertEqual(out["shadow_capped_count"], 1)
        self.assertEqual((out["passed_count"], out["rejected_count"]), (1, 4))
        self.assertTrue(out["reconciliation_ok"])
        self.assertEqual(out["all_reason_counts"]["friction"], 3)
        self.assertEqual(out["all_reason_counts"]["scout_volume"], 4)
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")
        self.assertFalse(out["ledger_touched"])
        self.assertFalse(out["rule_changed"])

    def test_passed_is_dry_run_only(self):
        rec = gate_rejection_record(BASE)
        self.assertEqual(rec["execution"], "NONE_DRY_RUN")
        self.assertFalse(rec["execution_performed"])
        self.assertAlmostEqual(rec["total_friction_r"], 0.11)
        self.assertEqual(rec["cost_reconciliation"], "OK")

    def test_missing_cost_component_total_none(self):
        rec = gate_rejection_record(dict(BASE, spread_r=None))
        self.assertIsNone(rec["total_friction_r"])
        self.assertEqual(rec["cost_reconciliation"], "DATA_GAP")

    def test_mismatched_supplied_total_not_double_counted(self):
        rec = gate_rejection_record(dict(BASE, friction_r=0.22))
        self.assertAlmostEqual(rec["total_friction_r"], 0.11)
        self.assertEqual(rec["cost_reconciliation"],
                         "MISMATCH_COMPONENT_SUM_USED")

    def test_duplicate_signal_and_event_clustering(self):
        later = dict(BASE, signal_id="s9",
                     timestamp="2026-12-27T09:00:00+00:00")
        out = gate_rejection_counterfactual_audit([BASE, dict(BASE), later])
        self.assertEqual(out["record_count"], 2)
        self.assertEqual(out["independent_event_count"], 1)

    def test_cohorts_and_resolver_integrity(self):
        out = gate_rejection_counterfactual_audit([BASE])
        self.assertEqual(
            out["friction_cohorts"]["<=0.20R"]["signal_count"], 1)
        self.assertEqual(
            out["scout_volume_cohorts"]["2x+ control"]["signal_count"], 1)
        ri = out["resolver_integrity"]
        self.assertEqual(ri["status_counts"]["PENDING"], 1)
        self.assertFalse(ri["zero_imputed"])
        self.assertFalse(ri["limit_touch_is_fill"])
        self.assertTrue(ri["ledger_isolated"])

    def test_open_position_integrity_no_closed_stats(self):
        pos = dict(symbol="DOSUSDT", direction="long", entry=0.05698,
                   margin=0.39041, signal_id="DOSUSDT:1",
                   opened_at="2026-12-27T10:45:06+05:00")
        out = open_shadow_position_integrity(pos)
        self.assertEqual(out["position_status"], "OPEN")
        self.assertEqual(out["entry_price"], 0.05698)
        self.assertIsNone(out["last_mark_price"])
        self.assertIsNone(out["unrealized_pnl"])
        self.assertEqual(out["unrealized_pnl_status"], "DATA_GAP")
        self.assertFalse(out["included_in_closed_stats"])
        self.assertFalse(out["execution_performed"])


if __name__ == "__main__":
    unittest.main()
