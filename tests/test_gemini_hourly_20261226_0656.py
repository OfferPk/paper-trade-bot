import sys, unittest
sys.path.insert(0, "src")
from paper_trade_bot.diagnostics import virtual_be_partial_1r

class TestGemini0656(unittest.TestCase):
    def test_hits_1r_then_stop_virtual_be_zero(self):
        r = virtual_be_partial_1r(1.1034, -1.0)
        self.assertEqual(r["virtual_be_at_1r_net_r"], 0.0)
        self.assertEqual(r["virtual_partial50_at_1r_net_r"], 0.5)
        self.assertEqual(r["giveback_r_diag"], 2.1034)
        self.assertTrue(r["diagnostic_only"])

    def test_mfe_below_1r_virtual_equals_actual(self):
        r = virtual_be_partial_1r(0.6, -1.0)
        self.assertEqual(r["virtual_be_at_1r_net_r"], -1.0)
        self.assertEqual(r["virtual_partial50_at_1r_net_r"], -1.0)

    def test_missing_data_none_not_guessed(self):
        r = virtual_be_partial_1r(None, -1.0)
        self.assertIsNone(r["virtual_be_at_1r_net_r"])
        self.assertEqual(r["virtual_be_basis"], "insufficient_data")

if __name__ == "__main__":
    unittest.main()
