"""Claude 2026-12-25 08:56 integrity: AERO time-stop determinism.

Entry 04:57 PKT, 4 ghantay ka time-stop 08:57 par poora. Sequential
5m exit mein exit_at pehli band candle ka waqt (09:00 PKT) aur exit
qeemat usi candle ki honi chahiye, scan ke waqt ki nahi. Wohi data
09:01 aur 10:56 par chalane se natija bilkul ek ho, aur exit ke
baad ki candles natija na badlein. Koi qaida nahi badalta, naye
logger nahi (Claude: replay aur AERO exit test pehle)."""
import copy
import unittest
from datetime import datetime, timedelta, timezone

from paper_trade_bot.data import Candle
from paper_trade_bot.dream import (check_challenge_exit_sequential,
                                   new_challenge, open_challenge_trade)
from tests.test_claude_adaptive_2256 import CONFIG
from tests.test_dream_engine import good_score

PKT = timezone(timedelta(hours=5))
OPENED = datetime(2026, 12, 25, 4, 57, tzinfo=PKT)


def candles_5m():
    out = []
    t = datetime(2026, 12, 25, 5, 0, tzinfo=PKT)
    while t <= datetime(2026, 12, 25, 11, 0, tzinfo=PKT):
        # 09:05 ke baad tez harkat: exit ke baad hai, natija na badlay
        spike = t >= datetime(2026, 12, 25, 9, 5, tzinfo=PKT)
        close = 110.0 if spike else 100.5
        out.append(Candle(
            day=t.date(), symbol="SOLUSDT", open=100.5,
            high=110.5 if spike else 100.6,
            low=100.4, close=close, volume=1000.0, source="test",
            open_time_ms=int(t.timestamp() * 1000),
            close_time_ms=int((t + timedelta(minutes=5)).timestamp()
                              * 1000)))
        t += timedelta(minutes=5)
    return out


def run(now):
    ch = new_challenge(CONFIG)
    open_challenge_trade(ch, good_score(), CONFIG, now=OPENED)
    closed = check_challenge_exit_sequential(
        ch, CONFIG, candles_5m(), now=now)
    return ch, closed


class TestClaude0856(unittest.TestCase):
    def test_time_stop_exit_at_first_closed_candle(self):
        _, closed = run(datetime(2026, 12, 25, 9, 1, tzinfo=PKT))
        self.assertIsNotNone(closed)
        self.assertIn("time-stop", closed["exit_reason"])
        exit_at = datetime.fromisoformat(closed["exit_at"])
        self.assertEqual(exit_at.astimezone(PKT),
                         datetime(2026, 12, 25, 9, 0, tzinfo=PKT))

    def test_same_data_later_scan_identical_result(self):
        ch1, closed1 = run(datetime(2026, 12, 25, 9, 1, tzinfo=PKT))
        ch2, closed2 = run(datetime(2026, 12, 25, 10, 56, tzinfo=PKT))
        self.assertEqual(closed1, closed2)
        self.assertEqual(ch1["closed_trades"], ch2["closed_trades"])
        self.assertEqual(ch1["account"]["cash"],
                         ch2["account"]["cash"])
        self.assertIsNone(ch2["open_trade"])

    def test_no_exit_before_time_stop_candle_closes(self):
        ch = new_challenge(CONFIG)
        open_challenge_trade(ch, good_score(), CONFIG, now=OPENED)
        closed = check_challenge_exit_sequential(
            ch, CONFIG, candles_5m(),
            now=datetime(2026, 12, 25, 8, 58, tzinfo=PKT))
        self.assertIsNone(closed)
        self.assertIsNotNone(ch["open_trade"])


if __name__ == "__main__":
    unittest.main()
