"""Claude CFO 2027-01-01 13:06: forward shadow asal shuru, health ledger."""
import unittest
from paper_trade_bot.diagnostics import forward_shadow_health_ledger

SLOTS = ["2027-01-01T12:00:00+05:00", "2027-01-01T13:00:00+05:00",
         "2027-01-01T14:00:00+05:00"]


class T(unittest.TestCase):
    def test_missed_scan_not_backfilled(self):
        out = forward_shadow_health_ledger([], SLOTS[0], SLOTS)
        self.assertEqual(out["missed_scans"], 3)
        self.assertFalse(out["records"][0]["backfilled_into_count"])

    def test_duplicate_slot_counted_once(self):
        row = {"slot_start_pkt": SLOTS[1], "status": "completed",
               "symbols_scanned": 20, "signal": None}
        out = forward_shadow_health_ledger([row, dict(row)], SLOTS[0], SLOTS)
        self.assertEqual(out["duplicate_slots_skipped"], 1)
        self.assertEqual(out["completed_slots"], 1)
        self.assertFalse(out["no_signal_is_failure"])

    def test_signal_before_start_not_counted_age_kept(self):
        row = {"slot_start_pkt": SLOTS[0], "status": "completed",
               "signal": {"symbol": "XRPUSDT", "signal_age_seconds": 42}}
        out = forward_shadow_health_ledger([row], SLOTS[1], SLOTS)
        self.assertEqual(out["counted_signals"], 0)
        self.assertEqual(out["records"][0]["signal_age_seconds"], 42)
        self.assertEqual(out["rule_change"], "NONE")


if __name__ == "__main__":
    unittest.main()
