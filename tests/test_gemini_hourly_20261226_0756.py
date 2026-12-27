import os, tempfile, unittest
from paper_trade_bot.diagnostics import audit_scan_parity, atomic_write_text, quarantined_ticker_mismatch

class Test0756(unittest.TestCase):
    def test_missing_scan_files_flagged(self):
        r = audit_scan_parity(["0659","0709"], ["0659","0704","0709"], wallet_try_delta=56, documented_signals=46)
        self.assertEqual(r["flag"], "PERSISTENCE_MISMATCH")
        self.assertEqual(r["missing_run_ids"], ["0704"])
    def test_parity_ok(self):
        r = audit_scan_parity(["0659"], ["0659"], wallet_try_delta=2, documented_signals=2)
        self.assertEqual(r["flag"], "OK")
    def test_atomic_write_no_partial(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "scan.txt")
            atomic_write_text(p, "run_id 0756\n")
            self.assertEqual(open(p).read(), "run_id 0756\n")
            self.assertFalse(os.path.exists(p + ".tmp"))
    def test_lit_quarantine(self):
        # LIT 2.6215 vs binance 0.743 = 71.657% farq > 25%
        self.assertTrue(quarantined_ticker_mismatch(2.6215, 0.743)["quarantined_ticker_mismatch"])
        self.assertFalse(quarantined_ticker_mismatch(100.0, 100.1)["quarantined_ticker_mismatch"])

if __name__ == "__main__":
    unittest.main()
