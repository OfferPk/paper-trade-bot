import copy
import unittest

from paper_trade_bot.rejected_80plus_missed_edge_audit import (
    cohort_labels, rejected_80plus_missed_edge_audit)

SCOUT = "SCOUT_VOLUME_REJECTED_80_PLUS"
FRICTION = "FRICTION_REJECTED_80_PLUS"


def rec(cid, reasons, event="e1", score=86.0, horizon=None):
    row = {"candidate_id": cid, "signal_id": "s-" + cid,
           "event_id": event, "symbol": "AAAUSDT", "direction": "long",
           "signal_timestamp": "2026-12-28T05:00:00+05:00",
           "raw_score": score, "effective_score": score,
           "volume_ratio": 1.1, "friction_r": 0.3,
           "primary_rejection_reason": reasons[0] if reasons else None,
           "all_rejection_reasons": reasons, "regime": "trending",
           "gate_config_hash": "cfg",
           "counterfactual_status": {"1H": "PENDING", "4H": "PENDING",
                                     "24H": "PENDING"}}
    if horizon:
        row["horizon_results"] = horizon
    return row


ROWS = [rec("c1", ["scout_volume"]),
        rec("c2", ["friction"], event="e2"),
        rec("c3", ["scout_volume", "friction"], event="e3")]


class MissedEdgeAuditTest(unittest.TestCase):
    def test_overlap_both_labels_one_event(self):
        self.assertEqual(cohort_labels(ROWS[2]), [SCOUT, FRICTION])
        out = rejected_80plus_missed_edge_audit(ROWS)
        self.assertEqual(out["independent_events"], 3)
        self.assertEqual(out["cohorts"][SCOUT]["candidates"], 2)
        self.assertEqual(out["cohorts"][FRICTION]["candidates"], 2)
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")
        self.assertFalse(out["counts_in_win_loss"])

    def test_below_80_not_labelled(self):
        self.assertEqual(cohort_labels(rec("x", ["friction"], score=79.9)),
                         [])

    def test_duplicate_candidate_counted_once(self):
        out = rejected_80plus_missed_edge_audit(ROWS + [ROWS[0]])
        self.assertEqual(out["observations"], 4)
        self.assertEqual(out["unique_candidates"], 3)
        self.assertEqual(out["duplicate_observations"], 1)

    def test_input_read_only(self):
        rows = copy.deepcopy(ROWS)
        rejected_80plus_missed_edge_audit(rows)
        self.assertEqual(rows, ROWS)

    def test_limit_touch_and_missing_cost_no_net(self):
        rows = [rec("c1", ["friction"], horizon={
                    "1H": {"status": "NO_FILL",
                           "fill_status": "FILL_UNVERIFIED",
                           "gross_r": 2.0, "cost_r": 0.1}}),
                rec("c2", ["friction"], event="e2", horizon={
                    "1H": {"status": "RESOLVED", "fill_status": "FILLED",
                           "gross_r": 1.0, "cost_r": None}})]
        out = rejected_80plus_missed_edge_audit(rows)
        h = out["cohorts"][FRICTION]["horizons"]["1H"]
        self.assertEqual(h["resolved"], 0)
        self.assertIsNone(h["net_expectancy_r"])

    def test_incomplete_horizon_pending(self):
        out = rejected_80plus_missed_edge_audit(ROWS)
        h = out["cohorts"][SCOUT]["horizons"]["24H"]
        self.assertEqual(h["statuses"], {"PENDING": 2})
        self.assertEqual(h["resolved"], 0)

    def test_resolved_stats_after_costs(self):
        rows = []
        for i, net in enumerate([1.0, -0.5, 0.5]):
            rows.append(rec("c%d" % i, ["scout_volume"],
                            event="e%d" % i, horizon={
                                "4H": {"status": "RESOLVED",
                                       "fill_status": "FILLED",
                                       "gross_r": net + 0.1,
                                       "cost_r": 0.1}}))
        out = rejected_80plus_missed_edge_audit(rows)
        h = out["cohorts"][SCOUT]["horizons"]["4H"]
        self.assertEqual(h["resolved"], 3)
        self.assertAlmostEqual(h["net_expectancy_r"], 1.0 / 3.0)
        self.assertAlmostEqual(h["profit_factor"], 3.0)
        self.assertEqual(out["resolved_independent_events"], 3)
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")


if __name__ == "__main__":
    unittest.main()
