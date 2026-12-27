"""Claude 2026-12-25 04:56 diagnostic: MFE/MAE v2 post-entry,
pre-entry candle audit, risk_fill_ratio, would_block_net_rr flag,
gross/net PnL alag. Qaida nahi badalta: net_rr gate lagu nahi,
ladder guard barqarar."""
import unittest
from datetime import date, datetime, timedelta, timezone

from paper_trade_bot.data import Candle
from paper_trade_bot.dream import (flag_legacy_mfe_mae,
                                   new_challenge, open_challenge_trade,
                                   post_entry_mfe_mae)
from paper_trade_bot.leverage import check_shadow_exit, sleeve_stats
from tests.test_chatgpt_adaptive_0156 import CONFIG
from tests.test_claude_adaptive_2256 import CONFIG as FULL_CONFIG
from tests.test_claude_adaptive_2256 import score

PKT = timezone(timedelta(hours=5))


def candle(start, high, low, close=None):
    return Candle(day=date(2026, 12, 25), symbol="AEROUSDT",
                  open=close or high, high=high, low=low,
                  close=close or high, volume=1.0,
                  open_time_ms=int(start.timestamp() * 1000),
                  close_time_ms=int(
                      (start + timedelta(minutes=1)).timestamp()
                      * 1000))


class TestClaude0456(unittest.TestCase):
    def test_aero_mfe_mae_entry_se_pehle_nahi_ginta(self):
        opened = datetime(2026, 12, 25, 4, 57, 15, tzinfo=PKT)
        trade = {"opened_at": opened.isoformat(), "entry": 0.401,
                 "entry_fill": 0.4012005, "stop": 0.391082,
                 "target": 0.415877}
        # Entry minute (04:57) aur us se pehle ki bari harkat bahar
        pre = candle(datetime(2026, 12, 25, 4, 57, tzinfo=PKT),
                     high=0.42, low=0.38)
        bridge = candle(datetime(2026, 12, 25, 4, 58, tzinfo=PKT),
                        high=0.403, low=0.400)
        bridge2 = candle(datetime(2026, 12, 25, 4, 59, tzinfo=PKT),
                         high=0.404, low=0.399)
        now = datetime(2026, 12, 25, 5, 0, tzinfo=PKT)
        mm = post_entry_mfe_mae(trade, [pre, bridge, bridge2], [],
                                now)
        self.assertEqual(mm["mfe_mae_basis"],
                         "post_entry_closed_1m5m_v2")
        self.assertEqual(mm["mfe_mae_unit"], "price_R")
        self.assertEqual(mm["uncovered_seconds"], 45)
        self.assertEqual(mm["mfe_mae_candles_used"], 2)
        self.assertLess(mm["mfe_r_v2"], 0.3)
        self.assertLess(mm["mae_r_v2"], 0.3)
        self.assertFalse(mm["exit_bar_ambiguous"])

    def test_legacy_flag_and_risk_fill(self):
        trade = {"mfe_r": 0.5929, "mae_r": 0.8401}
        flag_legacy_mfe_mae(trade)
        self.assertTrue(trade["mfe_mae_legacy"]
                        ["invalid_pre_entry_contaminated"])
        self.assertEqual(trade["mfe_mae_legacy"]["basis"],
                         "pre_fix_1h")
        self.assertEqual(trade["mfe_r"], 0.5929)  # purani mehfooz
        ch = new_challenge(FULL_CONFIG, created="2026-12-25")
        tr = open_challenge_trade(
            ch, score(), FULL_CONFIG,
            now=datetime(2026, 12, 25, 4, 57, tzinfo=PKT))
        self.assertIn("risk_fill_ratio", tr)
        self.assertIn("would_block_net_rr", tr)
        self.assertEqual(tr["pair_min_notional_usdt"], 1.0)
        self.assertFalse(tr["below_pair_min"])

    def test_leverage_entry_minute_exit_nahi(self):
        opened = datetime(2026, 12, 25, 0, 44, 37, tzinfo=PKT)
        trade = {"symbol": "UCNUSDT", "entry": 100.0, "stop": 99.0,
                 "target": 102.0, "liquidation_price": 98.0,
                 "margin": 1.0, "notional": 50.0,
                 "opened_at": opened.isoformat(),
                 "entry_candle_open_time_ms": int(
                     datetime(2026, 12, 25, 0, 43,
                              tzinfo=PKT).timestamp() * 1000)}
        exp = {"sleeves": {"50x": {"leverage": 50,
                                   "initial_capital": 10.0,
                                   "balance": 10.0,
                                   "open_trade": dict(trade),
                                   "closed_trades": []}}}
        # Entry minute candle low stop se neechay: exit nahi hona
        bad = candle(datetime(2026, 12, 25, 0, 44, tzinfo=PKT),
                     high=100.5, low=98.5, close=100.0)
        now = datetime(2026, 12, 25, 0, 46, tzinfo=PKT)
        self.assertIsNone(check_shadow_exit(exp, "50x", [bad],
                                            CONFIG, now=now))
        self.assertEqual(
            exp["sleeves"]["50x"]["open_trade"]
            ["exit_uncovered_seconds"], 23)

    def test_gross_net_alag(self):
        sleeve = {"leverage": 100, "initial_capital": 10.0,
                  "balance": 8.987, "open_trade": None,
                  "closed_trades": [
                      {"outcome": "lose", "pnl": -1.013,
                       "costs": {"total_cost": 0.5548},
                       "exit_at": "2026-12-25T04:34:00+05:00"}]}
        s = sleeve_stats(sleeve, day="2026-12-25")
        self.assertAlmostEqual(s["gross_pnl_before_costs"],
                               -0.4582, places=4)
        self.assertAlmostEqual(s["total_pnl"], -1.013, places=4)


if __name__ == "__main__":
    unittest.main()
