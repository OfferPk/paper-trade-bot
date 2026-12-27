import unittest
from paper_trade_bot.diagnostics import cross_ex_reason, unlisted_candidate_slots

class TestCrossExDiagnostics(unittest.TestCase):
    def test_reasons(self):
        self.assertEqual(cross_ex_reason({"reason":"Binance HTTP 400, OKX instrument nahi"}),"not_listed_external")
        self.assertEqual(cross_ex_reason({"reason":"request timeout"}),"api_timeout")
        self.assertEqual(cross_ex_reason({"confirm_price":1.1,"spread_pct":0.9,"reason":"farq zyada"}),"signal_disagreed")
    def test_unlisted_slots(self):
        recs=[{"symbol":"CTMUSDT","cross_exchange":{"reason":"HTTP 400"}},
              {"symbol":"CTMUSDT","cross_exchange":{"reason":"instrument nahi"}},
              {"symbol":"BTCUSDT","cross_exchange":{"confirmed":True}}]
        out=unlisted_candidate_slots(recs)
        self.assertEqual(out["unlisted_candidate_slots"],2)
        self.assertEqual(out["symbols"],["CTMUSDT"] and {"CTMUSDT":2})
    def test_skip_reason_tag_in_dream_source(self):
        import pathlib
        src=pathlib.Path("src/paper_trade_bot/dream.py").read_text()
        self.assertIn('"circuit_breaker_cooldown"',src)
        self.assertIn('"skip_reason"',src)
if __name__=="__main__":
    unittest.main()
