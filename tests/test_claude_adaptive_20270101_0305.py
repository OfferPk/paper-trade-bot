"""Claude CFO mukhtasar mashwara 2027-01-01 03:13 PKT.

QAIDON KE ANDAR: (1) live scanner aur backtest usi band candle par
ek hi signal dein; (2) AERO/CRV/XRP stale_signal_bug tag, purana
record na badlay, skill saboot na ginay; (3) cohort/sympathy mein
len-2 wali ghalti nahi (dono len-1 + entry_override par hain).
Qaida nahi badla, XRP stop/target barqarar.
"""
import inspect
import unittest

from paper_trade_bot import cli, sympathy
from paper_trade_bot.danger_skills import signal_for
from paper_trade_bot.diagnostics import stale_signal_bug_annotation
from tests.test_claude_adaptive_20270101_0105 import candles, falling_ind


class T(unittest.TestCase):
    def test_live_and_backtest_same_signal_same_candle(self):
        c, ind = candles(), falling_ind()
        i = len(c) - 2  # band candle jis ke baad ek aur candle hai
        ind[i]["ema20"] = 1000.0  # signal isi candle par banay
        live = signal_for("falling_market_short", c, ind, i, live=True)
        back = signal_for("falling_market_short", c, ind, i)
        self.assertIsNotNone(live)
        self.assertEqual(live, back)

    def test_stale_tag_without_mutating_record(self):
        for sym in ("AEROUSDT", "CRVUSDT", "XRPUSDT"):
            rec = {"symbol": sym, "pnl": 1.0}
            ann = stale_signal_bug_annotation(rec)
            self.assertTrue(ann["stale_signal_bug"])
            self.assertFalse(ann["skill_evidence"])
            self.assertNotIn("stale_signal_bug", rec)
        other = stale_signal_bug_annotation({"symbol": "ETHUSDT"})
        self.assertFalse(other["stale_signal_bug"])
        self.assertTrue(other["skill_evidence"])

    def test_cohort_sympathy_no_len_minus_2(self):
        self.assertIn("i = len(candles) - 1",
                      inspect.getsource(cli.cmd_cohort_scan))
        self.assertIn("i = len(candles) - 1",
                      inspect.getsource(sympathy.verify_candidate))


if __name__ == "__main__":
    unittest.main()
