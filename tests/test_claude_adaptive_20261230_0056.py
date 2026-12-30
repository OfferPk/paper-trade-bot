"""Claude Report #43: danger live max-hold bug fix + exit_bar fields."""
import sys, unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from paper_trade_bot.danger_skills import check_open_trade, HOLD_HOURS
PKT = timezone(timedelta(hours=5))
OPEN = datetime(2026, 12, 29, 15, 57, 44, tzinfo=PKT)

def ledger():
    return {"open_trade": {"symbol": "AEROUSDT", "skill": "liquidity_sweep_divergence",
            "direction": "long", "entry": 0.3794, "stop": 0.372201, "target": 0.397398,
            "margin": 20.0, "leverage": 5.0, "opened_at_pkt": OPEN.isoformat(),
            "entry_price_at_pkt": OPEN.isoformat()}, "closed_trades": []}

def candle(open_dt, high, low, close):
    return {"open_time_ms": int(open_dt.timestamp() * 1000), "open": close,
            "high": high, "low": low, "close": close}

class DangerMaxHold(unittest.TestCase):
    def test_hold_48h(self):
        self.assertEqual(HOLD_HOURS["liquidity_sweep_divergence"], 48)
    def test_target_inside_horizon_exit_bar_fields(self):
        led = ledger()
        c = candle(OPEN + timedelta(hours=2), 0.40, 0.38, 0.395)
        closed = check_open_trade(led, [c], 60, now=OPEN + timedelta(hours=3))
        self.assertEqual(closed["exit_reason"], "target")
        self.assertIn("exit_bar_open_at", closed); self.assertIn("exit_bar_close_at", closed)
        self.assertEqual(closed["exit_bar_interval_minutes"], 60)
        self.assertIsNone(led["open_trade"])
    def test_target_after_horizon_not_counted_time_stop(self):
        led = ledger()
        inside = candle(OPEN + timedelta(hours=47), 0.385, 0.375, 0.380)
        after = candle(OPEN + timedelta(hours=49), 0.45, 0.38, 0.44)
        closed = check_open_trade(led, [inside, after], 60, now=OPEN + timedelta(hours=50))
        self.assertEqual(closed["exit_reason"], "time_stop")
        self.assertEqual(closed["exit"], 0.380)
    def test_no_data_after_deadline_data_gap(self):
        led = ledger()
        self.assertIsNone(check_open_trade(led, [], 60, now=OPEN + timedelta(hours=50)))
        self.assertTrue(led["open_trade"]["data_gap"])
    def test_before_deadline_no_exit(self):
        led = ledger()
        c = candle(OPEN + timedelta(hours=2), 0.385, 0.375, 0.380)
        self.assertIsNone(check_open_trade(led, [c], 60, now=OPEN + timedelta(hours=3)))
if __name__ == "__main__":
    unittest.main()
