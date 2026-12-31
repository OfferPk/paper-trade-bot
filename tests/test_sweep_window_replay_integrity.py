import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from paper_trade_bot.diagnostics import historical_sweep_window_replay_integrity_v1 as f

S, I = 1733011200000, 900000
def row(ts, **kw):
    r = dict(symbol="BTCUSDT", timestamp_ms=ts, open=1.0, high=2.0,
             low=0.5, close=1.5, volume=10.0, complete=True); r.update(kw); return r
def rows(): return [row(S), row(S + I)]
def run(old=None, new=None, **kw):
    return f(old if old is not None else rows(),
             new if new is not None else rows(),
             start_ms=S, end_ms=S + 2 * I, interval_ms=I, **kw)

class ReplayIntegrityTest(unittest.TestCase):
    def test_identical_pass_and_hash_stable(self):
        a, b = run(), run()
        self.assertEqual(a["verdict"], "PASS"); self.assertEqual(a["input_hash"], b["input_hash"])
    def test_row_difference_blocked(self):
        self.assertIn("ROW_DIFFERENCE", run(new=[row(S), row(S + I, close=9.0)])["issues"])
    def test_duplicate_blocked(self):
        out = run(new=rows() + [row(S)]); self.assertIn("DUPLICATE_CANDLE", out["issues"])
    def test_missing_is_data_gap(self):
        out = run(new=[row(S)]); self.assertIn("DATA_GAP", out["issues"]); self.assertEqual(out["missing_candles"], 1)
    def test_incomplete_excluded_blocked(self):
        self.assertIn("INCOMPLETE_CANDLE", run(new=[row(S), row(S + I, complete=False)])["issues"])
    def test_end_boundary_exclusive_future_rejected(self):
        self.assertIn("OUT_OF_WINDOW", run(new=rows() + [row(S + 2 * I)])["issues"])
    def test_hash_mismatch_blocked(self):
        self.assertIn("HASH_MISMATCH", run(expected_input_hash="deadbeef")["issues"])
    def test_missing_ohlcv_not_guessed(self):
        self.assertIn("DATA_GAP", run(new=[row(S), row(S + I, volume=None)])["issues"])
    def test_no_execution_no_rule_change(self):
        out = run(); self.assertEqual(out["execution"], "NONE"); self.assertEqual(out["rule_change"], "NONE")
if __name__ == "__main__":
    unittest.main()
