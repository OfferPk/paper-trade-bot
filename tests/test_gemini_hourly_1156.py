import unittest
from paper_trade_bot.diagnostics import gate_funnel

class Gemini1156(unittest.TestCase):
    def test_stage1_fail_never_cap_bucket(self):
        f = gate_funnel([{"symbol": "A", "failed_trade_gates": ["momentum_lt_030"], "daily_cap_blocked": True}])
        self.assertEqual(f["stage1_fail"], 1)
        self.assertEqual(f["cap_blocked"], 0)
        self.assertEqual(f["tag_counts"]["momentum_lt_030"], 1)

    def test_stage1_pass_cap_blocked(self):
        f = gate_funnel([{"symbol": "B", "failed_trade_gates": [], "daily_cap_blocked": True},
                         {"symbol": "C", "failed_trade_gates": ["cost_lt_5x", "cross_ex"]}])
        self.assertEqual(f["cap_blocked"], 1)
        self.assertEqual(f["stage1_pass"], 1)
        self.assertIn("signals 2", f["line"])

if __name__ == "__main__":
    unittest.main()
