import copy
import unittest

from paper_trade_bot.entry_price_integrity_audit import (
    audit_record, entry_price_integrity_audit)


def rec(**over):
    row = {
        "signal_id": "s1", "event_id": "e1",
        "signal_timestamp": "2026-12-29T04:57:00+05:00",
        "candle_close_timestamp": "2026-12-29T04:00:00+05:00",
        "candle_interval": "60m",
        "signal_reference_price": 100.0,
        "last_closed_candle_close": 100.0,
        "live_observation_price": 101.0,
        "price_source": "mexc_klines_60m",
        "source_timestamp": "2026-12-29T04:57:00+05:00",
        "gate_config_version": "v1",
        "decision_price_type": "last_closed_candle_close",
    }
    row.update(over)
    return row


class EntryPriceIntegrityTests(unittest.TestCase):
    def test_ok_record_difference(self):
        out = audit_record(rec())
        self.assertEqual(out["data_quality_status"], "OK")
        self.assertAlmostEqual(out["price_difference_pct"], 1.0)

    def test_incomplete_candle_not_reference(self):
        out = audit_record(rec(
            candle_close_timestamp="2026-12-29T05:00:00+05:00"))
        self.assertIn("incomplete_candle_reference", out["issues"])
        self.assertEqual(out["data_quality_status"], "INVALID")

    def test_future_source_timestamp_rejected(self):
        out = audit_record(rec(
            source_timestamp="2026-12-29T05:30:00+05:00"))
        self.assertIn("future_source_timestamp", out["issues"])

    def test_stale_live_observation_flagged(self):
        out = audit_record(rec(
            source_timestamp="2026-12-29T04:00:00+05:00"))
        self.assertIn("stale_live_observation", out["issues"])

    def test_historical_price_immutable_and_input_untouched(self):
        row = rec()
        snapshot = copy.deepcopy(row)
        out = audit_record(row)
        self.assertEqual(row, snapshot)
        self.assertEqual(out["signal_reference_price"], 100.0)

    def test_duplicate_signal_counted_once(self):
        out = entry_price_integrity_audit([rec(), rec()])
        self.assertEqual(out["summary"]["records"], 1)
        self.assertEqual(out["summary"]["duplicate_signal_ids_skipped"], 1)

    def test_missing_price_data_gap_never_zero(self):
        out = audit_record(rec(signal_reference_price=None,
                               live_observation_price=None))
        self.assertEqual(out["data_quality_status"], "DATA_GAP")
        self.assertIsNone(out["price_difference_pct"])

    def test_live_and_candle_close_never_interchanged(self):
        out = audit_record(rec(signal_reference_price=101.0))
        self.assertIn("live_price_interchanged", out["issues"])
        self.assertFalse(entry_price_integrity_audit([rec()])
                         ["gate_change_allowed"])


if __name__ == "__main__":
    unittest.main()
