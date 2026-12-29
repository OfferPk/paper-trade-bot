"""Claude Report #37: parity_v2 + entry source diagnostic tests."""
import sys, pathlib, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))
from paper_trade_bot.diagnostics import (parity_v2_exit_code, parity_v2_cash_ok,
                                         entry_source_classification)

class TestClaude37(unittest.TestCase):
    def test_time_stop_labels_one_code(self):
        self.assertEqual(parity_v2_exit_code("time-stop (4.0 ghantay)"), "TIME_STOP")
        self.assertEqual(parity_v2_exit_code("time-stop max-hold (4.0 ghantay)"), "TIME_STOP")
        self.assertEqual(parity_v2_exit_code("stop-loss"), "STOP_LOSS")
        self.assertEqual(parity_v2_exit_code("target"), "TARGET")

    def test_cash_v2_tolerance_six_rows(self):
        rows = [{"pnl": p} for p in (-0.10978, 0.032552, -0.012345, 0.051338, -0.067884, -0.003448)]
        r = parity_v2_cash_ok(rows, 10.0, 9.890435)
        self.assertEqual(r["tolerance"], 3e-6)
        self.assertTrue(r["cash_ok_v2"])  # farq 2e-6, v1 1e-6 par FAIL tha

    def test_entry_stale_1h_close_near(self):
        # NEAR 2026-12-24 20:08 PKT: entry 2.2525 = aakhri band 1h close,
        # maujooda minute low-high 2.2658-2.2756 se bahar.
        r = entry_source_classification(2.2525, {"l": 2.2658, "h": 2.2756}, 2.2525)
        self.assertEqual(r["verdict"], "STALE_1H_CLOSE")
        self.assertTrue(r["matches_last_closed_1h_close"])
        self.assertFalse(r["inside_current_1m"])

    def test_entry_inside_current_minute(self):
        r = entry_source_classification(70.48, {"l": 70.47, "h": 70.51}, 70.46)
        self.assertEqual(r["verdict"], "INSIDE_CURRENT_1M")

if __name__ == "__main__":
    unittest.main()
