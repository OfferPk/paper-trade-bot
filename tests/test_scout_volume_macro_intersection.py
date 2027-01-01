import unittest

from paper_trade_bot.diagnostics import (
    scout_volume_macro_intersection_reconciliation_v1 as audit)


def rec(**over):
    base = {
        "signal_id": "s1", "event_id": "e1", "symbol": "XEFUSDT",
        "regime": "trending", "score": 81.20, "volume_ratio": 1.237,
        "scout_volume_pass": False, "macro_pass": False,
        "signal_time": "2027-01-01T02:57:00+05:00",
        "candle_complete": True,
        "gate_trace": {"scout_volume": "FAIL", "macro": "FAIL"},
        "horizons": {"1H": {"status": "PENDING"},
                     "4H": {"status": "PENDING"},
                     "24H": {"status": "PENDING"}},
    }
    base.update(over)
    return base


class ScoutVolumeMacroIntersectionTest(unittest.TestCase):
    def test_xef_both_fail_group(self):
        out = audit([rec()], now="2027-01-01T03:00:00+05:00")
        self.assertEqual(out["groups"]["both_fail"]["events"], 1)
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")

    def test_four_groups_separate(self):
        out = audit([
            rec(signal_id="s1", event_id="e1", macro_pass=True),
            rec(signal_id="s2", event_id="e2", scout_volume_pass=True),
            rec(signal_id="s3", event_id="e3"),
            rec(signal_id="s4", event_id="e4", scout_volume_pass=True,
                macro_pass=True),
        ], now="2027-01-01T03:00:00+05:00")
        for name in ("scout_volume_only", "macro_only", "both_fail",
                     "all_gates_pass_control"):
            self.assertEqual(out["groups"][name]["events"], 1, name)

    def test_duplicate_event_once(self):
        out = audit([rec(), rec(signal_id="s2")],
                    now="2027-01-01T03:00:00+05:00")
        self.assertEqual(out["counted_events"], 1)
        self.assertEqual(out["duplicates_skipped"], 1)

    def test_no_fill_net_r_none_not_zero(self):
        r = rec(horizons={"24H": {"status": "RESOLVED",
                                  "fill_status": "NO_FILL",
                                  "net_r": 0.0}})
        out = audit([r], now="2027-01-01T03:00:00+05:00")
        row = [x for x in out["records"] if x["counted"]][0]
        self.assertIsNone(row["horizons"]["24H"]["net_r"])
        self.assertEqual(
            out["groups"]["both_fail"]["independent_resolved"], 0)

    def test_future_and_incomplete_rejected(self):
        out = audit([
            rec(signal_id="s1", event_id="e1",
                signal_time="2027-01-02T00:00:00+05:00"),
            rec(signal_id="s2", event_id="e2", candle_complete=False),
            rec(signal_id="s3", event_id="e3", score=79.9),
        ], now="2027-01-01T03:00:00+05:00")
        self.assertEqual(out["counted_events"], 0)
        self.assertEqual(out["future_data_leakage"], 0)

    def test_resolved_stats_and_delayed_excluded(self):
        rows = []
        for i in range(30):
            rows.append(rec(
                signal_id=f"s{i}", event_id=f"e{i}",
                horizons={"24H": {"status": "RESOLVED",
                                  "fill_status": "FILLED",
                                  "net_r": 0.5 if i % 2 else -0.25}}))
        rows.append(rec(
            signal_id="sd", event_id="ed",
            horizons={"24H": {"status": "RESOLVED",
                              "fill_status": "FILLED", "net_r": 9.0,
                              "delayed": True}}))
        out = audit(rows, now="2027-01-01T03:00:00+05:00")
        stats = out["groups"]["both_fail"]
        self.assertEqual(stats["independent_resolved"], 30)
        self.assertAlmostEqual(stats["expectancy_r"], 0.125)
        self.assertEqual(stats["verdict"], "READY_FOR_REVIEW")


if __name__ == "__main__":
    unittest.main()
