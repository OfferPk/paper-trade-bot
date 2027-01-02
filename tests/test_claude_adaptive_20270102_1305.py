import unittest
from paper_trade_bot.diagnostics import (diary_event_key,
    diary_gate_fields, diary_dedupe)

class TestDiaryKey1305(unittest.TestCase):
    def test_key_canonical(self):
        self.assertEqual(diary_event_key(symbol="crvusdt", timeframe="30m",
            side="LONG", signal_bar_close_at="2027-01-02T12:30:00+05:00"),
            "CRVUSDT|30m|long|2027-01-02T12:30:00+05:00")
    def test_failed_gate_count_and_near_miss(self):
        self.assertEqual(diary_gate_fields(["volume"])["failed_gate_count"], 1)
        self.assertTrue(diary_gate_fields(["volume"])["is_near_miss"])
        f = diary_gate_fields(["volume", "trend", "ema200"])
        self.assertEqual(f["failed_gate_count"], 3)
        self.assertFalse(f["is_near_miss"]); self.assertIsNone(f["blocking_gate"])
        self.assertEqual(diary_gate_fields([])["failed_gate_count"], 0)
    def test_dedupe_one_key_one_record(self):
        ev = {"symbol": "CRVUSDT", "timeframe": "30m", "side": "long",
              "signal_bar_close_at": "2027-01-02T12:30:00+05:00"}
        out = diary_dedupe([ev, dict(ev), {**ev, "side": "short"}])
        self.assertEqual(out["kept_count"], 2)
        self.assertEqual(out["duplicate_count"], 1)
        self.assertEqual(out["rule_change"], "NONE")
if __name__ == "__main__":
    unittest.main()
