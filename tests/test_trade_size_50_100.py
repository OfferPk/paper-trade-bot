"""Chief hukm 2027-01-01 21:44 PKT: trade size 50-100 margin.

Agli cohort/danger/sympathy entry margin 100, leverage 5x wohi,
gates nahi badlay, khuli purani trade (margin 20) peeche se nahi
badli. Sirf farzi paisa.
"""
import json
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from paper_trade_bot.danger_skills import check_open_trade
from paper_trade_bot.reset import (LIVE_MARGIN, LIVE_NOTIONAL, PKT,
                                   live_margin, new_cohorts,
                                   open_cohort_trade, open_daily_trade,
                                   new_daily_target)
from paper_trade_bot.sympathy import open_trade as sympathy_open

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2027, 1, 1, 22, 1, tzinfo=PKT)
CONFIG = {"reset": {"margin": 100.0, "min_volume_ratio": 3.0,
                    "cost_cap_multiple": 3.0}}


def sig():
    return {"symbol": "BTCUSDT", "strategy": "cohort_15m",
            "timeframe_minutes": 15, "direction": "long",
            "entry": 100.0, "price": 100.0, "stop": 99.0,
            "target": 102.0, "volume_ratio": 3.5,
            "target_distance_pct": 2.0, "stop_distance_pct": 1.0,
            "rsi": 55.0, "candle_open_time_ms": 0}


def danger_ledger(margin):
    opened = NOW - timedelta(hours=2)
    trade = {"symbol": "XRPUSDT", "skill": "falling_market_short",
             "direction": "short", "timeframe_minutes": 60,
             "entry": 100.0, "stop": 101.0, "target": 97.5,
             "margin": margin, "leverage": 5.0,
             "opened_at_pkt": opened.isoformat(),
             "entry_price_at_pkt": opened.isoformat(),
             "paper_only": True}
    if margin >= 50:
        trade["notional"] = margin * 5.0
    return {"paper_only": True, "open_trade": trade,
            "closed_trades": []}, opened


def exit_candles(opened):
    bar = opened + timedelta(hours=1)
    return [{"open_time_ms": int(bar.timestamp() * 1000),
             "open": 100.5, "high": 101.5, "low": 100.0,
             "close": 101.0, "volume": 10}]


class TestTradeSize(unittest.TestCase):
    def test_config_margin_range_mein_gates_wohii(self):
        cfg = json.loads((ROOT / "config.json").read_text())
        self.assertTrue(50 <= cfg["reset"]["margin"] <= 100)
        self.assertEqual(cfg["reset"]["min_volume_ratio"], 3.0)
        self.assertEqual(cfg["reset"]["leverage"], 5)
        self.assertEqual(live_margin(cfg), 100.0)
        with self.assertRaises(ValueError):
            live_margin({"reset": {"margin": 20.0}})

    def test_cohort_nayi_entry_margin_100(self):
        opened = open_cohort_trade(new_cohorts(), sig(), [], CONFIG,
                                   now=NOW)
        self.assertIsNotNone(opened)
        self.assertEqual(opened["margin"], 100.0)
        self.assertEqual(opened["leverage"], 5.0)
        self.assertEqual(opened["notional"], 500.0)

    def test_sympathy_nayi_entry_margin_100(self):
        ledger = {"open_trade": None, "closed_trades": []}
        cand = {"symbol": "ETHUSDT", "leader": "BTCUSDT",
                "timeframe_minutes": 60}
        opened = sympathy_open(ledger, cand, sig(), now=NOW)
        self.assertEqual(opened["margin"], LIVE_MARGIN)
        self.assertEqual(opened["notional"], LIVE_NOTIONAL)

    def test_khuli_purani_trade_size_nahi_badla(self):
        # XRP jaisi khuli trade margin 20, notional field nahi:
        # exit hisaab 100 notional par hi hoga, 500 par nahi.
        ledger, opened = danger_ledger(20.0)
        closed = check_open_trade(ledger, exit_candles(opened), 60,
                                  now=NOW)
        self.assertIsNotNone(closed)
        self.assertEqual(closed["margin"], 20.0)
        self.assertAlmostEqual(closed["gross_pnl"], -1.0, places=4)
        self.assertLess(closed["pnl"], -1.0)  # costs ke baad net
        self.assertGreater(closed["pnl"], -2.0)

    def test_nayi_danger_trade_bara_net(self):
        ledger, opened = danger_ledger(100.0)
        closed = check_open_trade(ledger, exit_candles(opened), 60,
                                  now=NOW)
        self.assertEqual(closed["margin"], 100.0)
        self.assertAlmostEqual(closed["gross_pnl"], -5.0, places=4)

    def test_daily_sleeve_apni_had_mein(self):
        daily = new_daily_target()
        opened = open_daily_trade(daily, sig(), [], CONFIG, now=NOW)
        if opened is not None:
            self.assertLessEqual(opened["margin"], 10.0)


if __name__ == "__main__":
    unittest.main()
