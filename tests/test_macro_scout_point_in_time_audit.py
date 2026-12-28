import copy
import unittest

from paper_trade_bot.macro_scout_rejection_point_in_time_audit import (
    COHORT_BOTH, COHORT_MACRO, COHORT_SCOUT, cohort_labels,
    macro_scout_rejection_point_in_time_audit, resolve_horizons)


def rec(cid="mpon", reasons=("macro", "scout_volume"), event="e1",
        macro_ts="2026-12-28T13:21:00+05:00", horizon=None):
    row = {
        "signal_id": "s-" + cid, "event_id": event,
        "experiment_id": "exp-1", "symbol": "MPONUSDT",
        "direction": "long",
        "signal_timestamp": "2026-12-28T13:21:00+05:00",
        "candle_close_timestamp": "2026-12-28T13:00:00+05:00",
        "source_data_timestamp": "2026-12-28T13:21:00+05:00",
        "raw_score": 90.80, "effective_score": 90.80,
        "volume_ratio": 1.068, "volume_baseline": 1000.0,
        "macro_inputs": {"timestamp": macro_ts, "bullish": "0/2"},
        "macro_status": "failed", "friction_r": 0.155,
        "primary_rejection_reason": reasons[0] if reasons else None,
        "all_rejection_reasons": list(reasons),
        "gate_config_hash": "cfg", "strategy_version": "v1",
    }
    if horizon:
        row["horizon_results"] = horizon
    return row


class MacroScoutPointInTimeAuditTests(unittest.TestCase):
    def test_mpon_both_cohort_counterfactual_only(self):
        out = macro_scout_rejection_point_in_time_audit([rec()])
        row = out["candidates"][0]
        self.assertEqual(row["cohorts"], [COHORT_BOTH])
        self.assertEqual(row["decision"], "REJECTED")
        self.assertIsNone(row["execution"])
        self.assertFalse(row["missed_profit"])
        self.assertEqual(out["cohort_independent_events"][COHORT_BOTH], 1)
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")
        self.assertFalse(out["gate_change_allowed"])

    def test_macro_only_and_scout_only_cohorts_separate(self):
        self.assertEqual(cohort_labels(["macro"]), [COHORT_MACRO])
        self.assertEqual(cohort_labels(["scout_volume"]), [COHORT_SCOUT])
        self.assertEqual(cohort_labels(["friction"]), [])

    def test_future_macro_data_excluded_from_decision(self):
        row = rec(macro_ts="2026-12-28T14:00:00+05:00")
        out = macro_scout_rejection_point_in_time_audit([row])
        got = out["candidates"][0]
        self.assertTrue(got["future_macro_data_excluded"])
        self.assertIsNone(got["macro_inputs"])
        self.assertEqual(got["status"], "DATA_GAP")

    def test_input_not_mutated_and_record_hash_stable(self):
        rows = [rec()]
        snapshot = copy.deepcopy(rows)
        first = macro_scout_rejection_point_in_time_audit(rows)
        second = macro_scout_rejection_point_in_time_audit(rows)
        self.assertEqual(rows, snapshot)
        self.assertEqual(first["candidates"][0]["record_hash"],
                         second["candidates"][0]["record_hash"])

    def test_duplicate_signal_and_same_event_counted_once(self):
        rows = [rec("a"), rec("a"), rec("b")]
        out = macro_scout_rejection_point_in_time_audit(rows)
        self.assertEqual(out["duplicates_skipped"], 1)
        self.assertEqual(len(out["candidates"]), 2)
        self.assertEqual(out["independent_events"], 1)

    def test_missing_field_data_gap_never_zero(self):
        row = rec()
        row["volume_baseline"] = None
        out = macro_scout_rejection_point_in_time_audit([row])
        got = out["candidates"][0]
        self.assertEqual(got["status"], "DATA_GAP")
        self.assertIn("volume_baseline", got["missing_fields"])
        self.assertIsNone(got["volume_baseline"])

    def test_limit_touch_fill_unverified_no_pnl(self):
        row = rec(horizon={"1H": {"status": "RESOLVED",
                                  "fill_status": "LIMIT_TOUCH",
                                  "gross_r": 2.0}})
        out = macro_scout_rejection_point_in_time_audit([row])
        h = out["candidates"][0]["horizons"]["1H"]
        self.assertEqual(h["fill_status"], "FILL_UNVERIFIED")
        self.assertIsNone(h["gross_r"])
        self.assertIsNone(h["net_r"])

    def test_costs_not_double_counted_missing_component_none(self):
        full = rec(horizon={"1H": {
            "status": "RESOLVED", "fill_status": "FILLED", "gross_r": 1.0,
            "spread_r": 0.01, "slippage_r": 0.02, "fees_r": 0.03}})
        h = macro_scout_rejection_point_in_time_audit(
            [full])["candidates"][0]["horizons"]["1H"]
        self.assertAlmostEqual(h["total_cost_r"], 0.06)
        self.assertAlmostEqual(h["net_r"], 0.94)
        partial = rec(horizon={"1H": {
            "status": "RESOLVED", "fill_status": "FILLED", "gross_r": 1.0,
            "fees_r": 0.03}})
        h2 = macro_scout_rejection_point_in_time_audit(
            [partial])["candidates"][0]["horizons"]["1H"]
        self.assertIsNone(h2["total_cost_r"])
        self.assertIsNone(h2["net_r"])

    def test_resolver_idempotent_and_horizons_independent(self):
        first = resolve_horizons({}, {("s1", "1H"): {
            "status": "RESOLVED", "fill_status": "FILLED", "gross_r": 1.0,
            "spread_r": 0.0, "slippage_r": 0.0, "fees_r": 0.0}})
        again = resolve_horizons(first, {
            ("s1", "1H"): {"status": "RESOLVED", "fill_status": "FILLED",
                           "gross_r": 9.0, "spread_r": 0.0,
                           "slippage_r": 0.0, "fees_r": 0.0},
            ("s1", "4H"): {"status": "PENDING"}})
        self.assertEqual(again[("s1", "1H")]["gross_r"], 1.0)
        self.assertEqual(again[("s1", "4H")]["status"], "PENDING")
        self.assertNotIn(("s1", "24H"), again)


if __name__ == "__main__":
    unittest.main()
