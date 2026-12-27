import unittest
from paper_trade_bot.diagnostics import summarize_resolved_by_gate

class TestGateScorecard(unittest.TestCase):
    def test_pure_vs_overlap(self):
        recs=[
         {"symbol":"AAA","failed_gates":["macro"],"status":"resolved","net_r":0.5,"opened_at":"2026-12-26T00:00:00+00:00"},
         {"symbol":"BBB","failed_gates":["macro","friction"],"status":"resolved","net_r":-1.0,"opened_at":"2026-12-26T00:00:00+00:00"},
         {"symbol":"CCC","failed_gates":["scout"],"status":"data_gap","net_r":9,"opened_at":"2026-12-26T00:00:00+00:00"}]
        out=summarize_resolved_by_gate(recs)["buckets"]
        self.assertEqual(out["macro_only"]["independent_count"],1)
        self.assertEqual(out["overlap"]["independent_count"],1)
        self.assertEqual(out["scout_only"]["data_gap"],1)
        self.assertEqual(out["scout_only"]["resolved_count"],0)
    def test_dedupe_4h(self):
        recs=[{"symbol":"AAA","failed_gates":["macro"],"status":"resolved","net_r":0.5,"opened_at":f"2026-12-26T0{h}:00:00+00:00"} for h in (0,1,5)]
        out=summarize_resolved_by_gate(recs)["buckets"]["macro_only"]
        self.assertEqual(out["resolved_count"],3)
        self.assertEqual(out["independent_count"],2)
if __name__=="__main__":
    unittest.main()
