import unittest
from datetime import datetime, timezone
from paper_trade_bot.diagnostics import stale_live_entry_replay
from paper_trade_bot.dream import DreamScore, open_challenge_trade, DreamError

class Claude0456(unittest.TestCase):
    def test_short_score_cannot_open_challenge(self):
        s = DreamScore(symbol="XPLUSDT", kind="scout", price=0.0236, regime="trending", total=80.25,
                       eligible=True, direction="short")
        ch = {"open_trade": None, "closed_trades": [],
              "account": {"cash": 9.89}}
        cfg = {"dream": {"min_score": 80}}
        with self.assertRaises(DreamError):
            open_challenge_trade(ch, s, cfg,
                                 now=datetime(2026,12,29,tzinfo=timezone.utc))
    def test_live_entry_first_1m_after_decision(self):
        trade = {"symbol":"T","opened_at":"2026-12-29T00:57:30+00:00",
                 "entry":100.0,"stop":98.0,"target":103.0,"pnl":-1.0,
                 "actual_risk":2.0,"quantity":1.0}
        candles = [
            {"open_time":"2026-12-29T00:57:00+00:00","open":101,"high":101,"low":101,"close":101},
            {"open_time":"2026-12-29T00:58:00+00:00","open":102,"high":106,"low":101.5,"close":105},
        ]
        r = stale_live_entry_replay(trade, candles, slippage_pct=0,
                                    round_trip_cost_pct=0)
        self.assertEqual(r["live_entry"], 102.0)
        self.assertEqual(r["drift_R"], 1.0)
        self.assertEqual(r["exit_reason_live"], "TARGET")
        self.assertTrue(r["stale_entry_flag"])
    def test_stop_before_target_same_candle(self):
        trade = {"symbol":"T","opened_at":"2026-12-29T00:57:30+00:00",
                 "entry":100.0,"stop":98.0,"target":103.0,"pnl":1.0,
                 "actual_risk":2.0,"quantity":1.0}
        candles = [{"open_time":"2026-12-29T00:58:00+00:00",
                    "open":100,"high":104,"low":97,"close":103}]
        r = stale_live_entry_replay(trade, candles, slippage_pct=0,
                                    round_trip_cost_pct=0)
        self.assertEqual(r["exit_reason_live"], "STOP_LOSS")
    def test_data_gap_no_live_candle(self):
        trade = {"symbol":"T","opened_at":"2026-12-29T00:57:30+00:00",
                 "entry":100.0,"stop":98.0,"target":103.0,"pnl":1.0,
                 "actual_risk":2.0,"quantity":1.0}
        r = stale_live_entry_replay(trade, [])
        self.assertEqual(r["exit_reason_live"], "data_gap")
        self.assertIsNone(r["R_live"])
if __name__ == "__main__":
    unittest.main()
