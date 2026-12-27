"""Claude adaptive 2026-12-25 00:56: eligible fallback + gap exit.

Top gates-pass coin stop-hadd (3.5%) par rukay to agla gates-pass
coin parkha jaye, har skip ki wajah log ho; candle stop se neechay
khule to exit open par; missing 5m candle par data_gap nishan.
"""
import json, unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from paper_trade_bot.data import Candle
from paper_trade_bot.dream import (DreamScore,
    check_challenge_exit_sequential, new_challenge,
    open_challenge_trade, open_first_eligible)
ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
PKT = timezone(timedelta(hours=5))
NOW = datetime(2026, 12, 25, 0, 57, tzinfo=PKT)

def river():
    # RIVER jaisa: score sab se ooncha, stop 4.91% door (hadd 3.5%).
    return DreamScore(symbol="RIVERUSDT", kind="scout", tier="candidate",
        price=1.2447, regime="trending", total=88.75, eligible=True,
        entry=1.2447, stop=1.1836, target=1.3363, source="test")

def xpl():
    return DreamScore(symbol="XPLUSDT", kind="scout", tier="candidate",
        price=0.0254, regime="trending", total=85.30, eligible=True,
        entry=0.0254, stop=0.02487, target=0.02620, source="test")

def candle(open_pkt, o, high, low, close):
    open_ms = int(open_pkt.timestamp() * 1000)
    return Candle(day=open_pkt.date(), symbol="NEARUSDT", open=o,
                  high=high, low=low, close=close, volume=1.0,
                  open_time_ms=open_ms,
                  close_time_ms=open_ms + 5 * 60 * 1000)

class TestClaude0056(unittest.TestCase):
    def test_top_skip_agla_gates_pass_khulta_hai(self):
        ch = new_challenge(CONFIG, created="2026-12-24")
        trade, skips = open_first_eligible(
            ch, [river(), xpl()], CONFIG, now=NOW)
        self.assertIsNotNone(trade)
        self.assertEqual(trade["symbol"], "XPLUSDT")
        self.assertEqual(len(skips), 1)
        self.assertEqual(skips[0]["symbol"], "RIVERUSDT")
        self.assertIn("3.5", skips[0]["reason"])

    def test_sab_rukain_to_trade_nahi_wajah_sab_ki(self):
        ch = new_challenge(CONFIG, created="2026-12-24")
        trade, skips = open_first_eligible(ch, [river()], CONFIG, now=NOW)
        self.assertIsNone(trade)
        self.assertEqual(len(skips), 1)
        self.assertIsNone(ch.get("open_trade"))

    def _open_near(self):
        ch = new_challenge(CONFIG, created="2026-12-24")
        score = DreamScore(symbol="NEARUSDT", kind="scout", tier="scout",
            price=2.2525, regime="trending", total=82.75, eligible=True,
            entry=2.2525, stop=2.2097, target=2.3168, source="test")
        open_challenge_trade(ch, score, CONFIG,
            now=datetime(2026, 12, 24, 20, 8, tzinfo=PKT))
        return ch

    def test_gap_open_stop_se_neechay_exit_open_par(self):
        ch = self._open_near()
        candles = [candle(datetime(2026, 12, 24, 23, 15, tzinfo=PKT),
                          2.19, 2.20, 2.185, 2.195)]
        closed = check_challenge_exit_sequential(
            ch, CONFIG, candles,
            now=datetime(2026, 12, 24, 23, 57, tzinfo=PKT))
        self.assertIsNotNone(closed)
        self.assertEqual(closed["exit"], 2.19)
        self.assertIn("gap", closed["exit_reason"])
        self.assertEqual(closed["outcome"], "lose")

    def test_missing_candle_data_gap_nishan(self):
        ch = self._open_near()
        candles = [
            candle(datetime(2026, 12, 24, 21, 0, tzinfo=PKT),
                   2.26, 2.27, 2.25, 2.26),
            candle(datetime(2026, 12, 24, 21, 30, tzinfo=PKT),
                   2.26, 2.27, 2.25, 2.26),
        ]
        check_challenge_exit_sequential(
            ch, CONFIG, candles,
            now=datetime(2026, 12, 24, 22, 0, tzinfo=PKT))
        self.assertTrue(ch["open_trade"].get("data_gap"))

if __name__ == "__main__":
    unittest.main()
