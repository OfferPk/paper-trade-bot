import unittest
from paper_trade_bot.leverage import sleeve_stats
class T(unittest.TestCase):
    def test_cost_drag(self):
        sleeve={"leverage":50,"balance":9.3448,"initial_capital":10.0,"open_trade":None,
        "closed_trades":[{"outcome":"lose","pnl":-0.6552,"margin":0.93,"exit_at":"2026-12-25T05:00:00+05:00","costs":{"total_cost":0.7224}}]}
        a=sleeve_stats(sleeve,"2026-12-25")["cost_drag_attribution"]
        self.assertAlmostEqual(a["gross_pnl"],0.0672,places=4)
        self.assertEqual(a["signal_failure_vs_cost_drag"],"cost_drag")
        self.assertIsNotNone(a["avg_cost_to_risk_ratio"])
if __name__=="__main__": unittest.main()
