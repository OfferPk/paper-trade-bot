import sys, unittest
sys.path.insert(0, "src")
from paper_trade_bot.diagnostics import cost_band

class CostBandTest(unittest.TestCase):
    def test_small_stop_infeasible(self):
        r = cost_band(0.25, 0.375)
        self.assertEqual(r["cost_band"], "<3x")
        self.assertFalse(r["feasible"])
    def test_large_stop_feasible(self):
        r = cost_band(0.50, 0.75)
        self.assertEqual(r["cost_band"], ">=5x")
        self.assertTrue(r["feasible"])
    def test_min_stop(self):
        self.assertAlmostEqual(cost_band(0.25, 0.375)["min_stop_pct_for_5x"], 0.4667, places=3)

if __name__ == "__main__":
    unittest.main()
