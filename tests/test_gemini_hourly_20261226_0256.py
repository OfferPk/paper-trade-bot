import sys, unittest
sys.path.insert(0, "src")
from paper_trade_bot.diagnostics import independent_clusters
class TestGemini0256(unittest.TestCase):
    def test_correlated_wins_one_cluster_per_symbol_window(self):
        closed=[
         {"symbol":"TIAUSDT","exit_at":"2026-12-26T02:33:00+05:00"},
         {"symbol":"TIAUSDT","exit_at":"2026-12-26T02:33:00+05:00"},
         {"symbol":"TIAUSDT","exit_at":"2026-12-26T02:39:00+05:00"},
         {"symbol":"PUMPUSDT","exit_at":"2026-12-26T02:45:00+05:00"},
         {"symbol":"PUMPUSDT","exit_at":"2026-12-26T02:45:00+05:00"},
         {"symbol":"TIAUSDT","exit_at":"2026-12-26T03:30:00+05:00"}]
        r=independent_clusters(closed)
        self.assertEqual(r["raw_closed_trades"],6)
        self.assertEqual(r["independent_clusters"],3)
        self.assertTrue(r["diagnostic_only"])
if __name__=="__main__": unittest.main()
