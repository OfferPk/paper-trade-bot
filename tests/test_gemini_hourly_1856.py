import unittest
from paper_trade_bot.diagnostics import (
    heartbeat_reconciler, data_gap_sensitivity)


class HeartbeatTest(unittest.TestCase):
    def test_missing_slots(self):
        exp = ["18:24", "18:29", "18:34"]
        ev = [{"slot": "18:34", "phase": "started"},
              {"slot": "18:34", "phase": "finished"}]
        r = heartbeat_reconciler(exp, ev)
        self.assertEqual(r["ok"], 1)
        self.assertEqual(r["missing"], ["18:24", "18:29"])
        self.assertEqual(r["rows"][0]["status"], "never_triggered")

    def test_crashed_mid_run(self):
        r = heartbeat_reconciler(
            ["18:24"], [{"slot": "18:24", "phase": "started"}])
        self.assertEqual(r["rows"][0]["status"], "crashed_mid_run")


class DataGapTest(unittest.TestCase):
    def test_rate_and_worst_case(self):
        r = data_gap_sensitivity(148, 31, 74, 0.5)
        self.assertEqual(r["data_gap_rate"], 0.5)
        self.assertLess(r["worst_case_win_rate"], 0.5)


if __name__ == "__main__":
    unittest.main()
