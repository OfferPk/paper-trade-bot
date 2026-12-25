import unittest
from paper_trade_bot.dream import vol_band, resolver_health

class Gemini2056(unittest.TestCase):
    def test_near_miss_band(self):
        self.assertEqual(vol_band(1.982), "1.8_to_2.0")
        self.assertEqual(vol_band(1.82), "1.8_to_2.0")
        self.assertEqual(vol_band(1.6), "1.5_to_1.8")
        self.assertEqual(vol_band(2.0), "2plus")
    def test_resolver_sync_error_and_floor(self):
        ch={"rejected_counterfactual_log":[
            {"status":"resolved","seq_status":"resolved"},
            {"status":"tracking","seq_status":"resolved"}]}
        h=resolver_health(ch)["rejected_counterfactual_log"]
        self.assertEqual(h["verified_floor_resolved"],1)
        self.assertTrue(h["resolution_sync_error"])
if __name__=="__main__":
    unittest.main()
