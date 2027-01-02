import tempfile, unittest
from pathlib import Path
from paper_trade_bot.reset import _indicators
from paper_trade_bot.volume_baseline_audit import build_event, build_report, record_event

def candles(vols):
    return [{"open":100,"high":101,"low":99,"close":100,"volume":v} for v in vols]

class T(unittest.TestCase):
    def test_baseline_prev20(self):
        ind=_indicators(candles([10]*20+[60]))[-1]
        self.assertEqual(ind["volume_baseline"],10); self.assertEqual(ind["volume_baseline_window"],20)
        self.assertEqual(ind["volume_ratio"],6)
    def test_event_flags_spike(self):
        e=build_event(symbol="BTCUSDT",timeframe_minutes=15,candle_open_time_ms=1,
            indicator={"volume_current":30,"volume_baseline":25,"volume_baseline_window":20,
            "volume_baseline_median":10,"volume_baseline_max":300,"volume_baseline_zero":0,"volume_ratio":1.2})
        self.assertIn("mean_spike_dominated",e["flags"]); self.assertTrue(e["median_shadow_gate_pass"])
        self.assertFalse(e["gate_pass"])
    def test_dedupe_and_aggregated(self):
        with tempfile.TemporaryDirectory() as d:
            e=build_event(symbol="ETHUSDT",timeframe_minutes=30,candle_open_time_ms=2,
                indicator={"volume_current":40,"volume_baseline":10,"volume_baseline_window":20,
                "volume_baseline_median":10,"volume_baseline_max":10,"volume_baseline_zero":0,"volume_ratio":4})
            self.assertTrue(record_event(e,root=Path(d))); self.assertFalse(record_event(e,root=Path(d)))
            r=build_report(root=Path(d)); self.assertEqual(r["aggregated"]["kul_check"],1)
            self.assertEqual(r["aggregated"]["gate_pass_pct"],100)
    def test_incomplete_window(self):
        ind=_indicators(candles([10]*5))[-1]
        self.assertIsNone(ind["volume_ratio"]); self.assertEqual(ind["volume_baseline_window"],4)
if __name__=="__main__": unittest.main()
