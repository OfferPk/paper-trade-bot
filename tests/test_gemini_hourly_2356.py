"""Gemini Agent 1 hourly 2026-12-24 23:56: sequential 5m exit check."""
import json, unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from paper_trade_bot.data import Candle
from paper_trade_bot.dream import (DreamScore,
    check_challenge_exit_sequential, new_challenge, open_challenge_trade)
ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
PKT = timezone(timedelta(hours=5))

def candle(open_pkt, high, low, close):
    open_ms = int(open_pkt.timestamp() * 1000)
    return Candle(day=open_pkt.date(), symbol="NEARUSDT", open=close,
                  high=high, low=low, close=close, volume=1.0,
                  open_time_ms=open_ms,
                  close_time_ms=open_ms + 5 * 60 * 1000)

class TestSequentialExit(unittest.TestCase):
    def _open(self):
        ch = new_challenge(CONFIG, created="2026-12-24")
        score = DreamScore(symbol="NEARUSDT", kind="scout", tier="scout",
            price=2.2525, regime="trending", total=82.75, eligible=True,
            entry=2.2525, stop=2.2097, target=2.3168, source="test")
        now = datetime(2026, 12, 24, 20, 8, tzinfo=PKT)
        open_challenge_trade(ch, score, CONFIG, now=now)
        return ch, now

    def test_stop_1h_ke_andar_laga_to_band_darj(self):
        # 23:15 wali 5m candle low stop se neechay, close wapas oopar:
        # purana 1H-only check miss karta tha, sequential pakray ga.
        ch, now = self._open()
        candles = [
            candle(datetime(2026, 12, 24, 23, 10, tzinfo=PKT),
                   2.2366, 2.2258, 2.2297),
            candle(datetime(2026, 12, 24, 23, 15, tzinfo=PKT),
                   2.2298, 2.2078, 2.2110),
            candle(datetime(2026, 12, 24, 23, 20, tzinfo=PKT),
                   2.2195, 2.2086, 2.2133),
        ]
        closed = check_challenge_exit_sequential(
            ch, CONFIG, candles,
            now=datetime(2026, 12, 24, 23, 57, tzinfo=PKT))
        self.assertIsNotNone(closed)
        self.assertEqual(closed["outcome"], "lose")
        self.assertEqual(closed["exit_reason"], "stop-loss")
        self.assertEqual(closed["exit_check_basis"],
                         "sequential_5m_closed_candles")
        # Exit waqt 23:15 candle ke band honay ka waqt (23:20 PKT),
        # scan ka waqt nahi.
        self.assertTrue(closed["exit_at"].startswith("2026-12-24T18:20"))
        self.assertIsNone(ch["open_trade"])
        self.assertEqual(len(ch["closed_trades"]), 1)

    def test_ek_candle_stop_target_dono_stop_pehle(self):
        ch, now = self._open()
        candles = [candle(datetime(2026, 12, 24, 21, 0, tzinfo=PKT),
                          2.3200, 2.2000, 2.2600)]
        closed = check_challenge_exit_sequential(
            ch, CONFIG, candles,
            now=datetime(2026, 12, 24, 22, 0, tzinfo=PKT))
        self.assertEqual(closed["exit_reason"], "stop-loss")
        self.assertEqual(closed["outcome"], "lose")

    def test_entry_se_pehle_candle_nazar_andaz(self):
        ch, now = self._open()
        candles = [candle(datetime(2026, 12, 24, 19, 0, tzinfo=PKT),
                          2.2600, 2.1000, 2.2500)]
        closed = check_challenge_exit_sequential(
            ch, CONFIG, candles,
            now=datetime(2026, 12, 24, 21, 0, tzinfo=PKT))
        self.assertIsNone(closed)
        self.assertIsNotNone(ch["open_trade"])

if __name__ == "__main__":
    unittest.main()
