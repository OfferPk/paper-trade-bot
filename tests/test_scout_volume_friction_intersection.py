import copy
import unittest

from paper_trade_bot.diagnostics import (
    scout_volume_friction_intersection_audit_v1 as audit)


def rec(**over):
    base = {
        "signal_id": "s1", "event_id": "e1", "symbol": "ELUSDT",
        "regime": "ranging", "score": 83.05, "volume_ratio": 1.557,
        "friction_r": 0.213,
        "signal_time": "2027-01-01T05:00:00+05:00",
        "candle_complete": True,
        "gate_config": {"score_min": 80, "scout_volume_min": 2.0,
                        "friction_max_r": 0.20},
        "horizons": {"1H": {"status": "PENDING"},
                     "4H": {"status": "PENDING"},
                     "24H": {"status": "PENDING"}},
    }
    base.update(over)
    return base


class ScoutVolumeFrictionIntersectionTest(unittest.TestCase):
    def test_el_both_gates_rejected_exact_values(self):
        out = audit([rec()], now="2027-01-01T05:05:00+05:00")
        self.assertEqual(out["groups"]["BOTH_GATES_REJECTED"]["events"], 1)
        row = [r for r in out["records"] if r["counted"]][0]
        self.assertEqual(row["friction_r"], 0.213)
        self.assertFalse(row["friction_pass"])
        self.assertFalse(row["scout_volume_pass"])  # 1.557x != 2x pass
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")
        self.assertEqual(out["rule_change"], "NONE")

    def test_four_groups_separate(self):
        out = audit([
            rec(signal_id="s1", event_id="e1", friction_r=0.10),
            rec(signal_id="s2", event_id="e2", volume_ratio=2.5),
            rec(signal_id="s3", event_id="e3"),
            rec(signal_id="s4", event_id="e4", volume_ratio=2.5,
                friction_r=0.10),
        ], now="2027-01-01T05:05:00+05:00")
        for name in ("scout_volume_only", "friction_only",
                     "BOTH_GATES_REJECTED", "all_gates_pass_control"):
            self.assertEqual(out["groups"][name]["events"], 1, name)

    def test_duplicate_event_once_resolver_idempotent(self):
        out = audit([rec(), rec(signal_id="s2")],
                    now="2027-01-01T05:05:00+05:00")
        self.assertEqual(out["counted_events"], 1)
        self.assertEqual(out["duplicates_skipped"], 1)

    def test_future_and_incomplete_rejected(self):
        out = audit([
            rec(signal_id="s1", event_id="e1",
                signal_time="2027-01-02T00:00:00+05:00"),
            rec(signal_id="s2", event_id="e2", candle_complete=False),
        ], now="2027-01-01T05:05:00+05:00")
        self.assertEqual(out["counted_events"], 0)

    def test_no_fill_no_pnl(self):
        r = rec(horizons={"24H": {"status": "RESOLVED",
                                  "fill_status": "NO_FILL", "net_r": 0.0}})
        out = audit([r], now="2027-01-01T05:05:00+05:00")
        row = [x for x in out["records"] if x["counted"]][0]
        self.assertIsNone(row["horizons"]["24H"]["net_r"])

    def test_cost_not_double_counted(self):
        r = rec(horizons={"24H": {"status": "RESOLVED",
                                  "fill_status": "FILLED",
                                  "gross_r": 1.0, "cost_r": 0.2,
                                  "net_r": 0.6}})  # gross - 2*cost
        out = audit([r], now="2027-01-01T05:05:00+05:00")
        h = [x for x in out["records"] if x["counted"]][0]["horizons"]["24H"]
        self.assertTrue(h["cost_double_count"])
        self.assertAlmostEqual(h["net_r"], 0.8)

    def test_gate_config_not_mutated(self):
        r = rec()
        before = copy.deepcopy(r)
        audit([r], now="2027-01-01T05:05:00+05:00")
        self.assertEqual(r, before)

    def test_quality_below_95_insufficient(self):
        rows = [rec(signal_id=f"s{i}", event_id=f"e{i}",
                    horizons={"24H": {"status": "RESOLVED",
                                      "fill_status": "FILLED",
                                      "net_r": 0.5}})
                for i in range(30)]
        rows.append(rec(signal_id="bad", event_id=None, score=None))
        rows.append(rec(signal_id="bad2", event_id=None, score=None))
        out = audit(rows, now="2027-01-01T05:05:00+05:00")
        self.assertLess(out["completeness_pct"], 95.0)
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")


if __name__ == "__main__":
    unittest.main()
