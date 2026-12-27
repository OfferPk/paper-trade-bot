import sys, unittest
sys.path.insert(0, "src")
from paper_trade_bot.diagnostics import short_gate_funnel, matched_pair_stats, gross_vs_net_pf
class TestGemini0356(unittest.TestCase):
    def test_short_funnel_counts_each_stage(self):
        recs=[{"direction_checked":"short","failed_stage":"trend"},
              {"direction_checked":"short","failed_stage":"momentum"},
              {"direction_checked":"short","failed_stage":"cross_exchange"},
              {"direction_checked":"short","failed_stage":"cost_gate"},
              {"direction_checked":"short","passed":True},
              {"direction_checked":"long","passed":True}]
        r=short_gate_funnel(recs)
        self.assertEqual((r["checked"],r["passed"]), (5,1))
        self.assertEqual(r["fail_trend"]+r["fail_momentum"]+r["fail_cross_exchange"]+r["fail_cost_gate"],4)
    def test_matched_pair_excludes_capped_sleeve_signal(self):
        a=[{"symbol":"TIAUSDT","entry_candle_open_time_ms":1,"pnl":0.1}]
        b=a+[{"symbol":"BTCUSDT","entry_candle_open_time_ms":2,"pnl":-0.3}]
        r=matched_pair_stats({"50x":a,"100x":b,"wallet":b})
        self.assertEqual(r["matched_signals"],1)
        self.assertEqual(r["sleeves"]["100x"]["band"],1)
    def test_gross_vs_net_pf(self):
        trades=[{"pnl":3.0,"costs":{"total_cost":1.4}},{"pnl":-4.0,"costs":{"total_cost":1.4}}]
        r=gross_vs_net_pf(trades)
        self.assertAlmostEqual(r["gross_pnl"],1.8); self.assertAlmostEqual(r["net_pnl"],-1.0)
        self.assertGreater(r["gross_pf"],r["net_pf"])
if __name__=="__main__": unittest.main()
