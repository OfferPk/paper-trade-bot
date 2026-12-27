import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from paper_trade_bot.diagnostics import repeated_signal_event_audit


def sig(**kw):
    base = {"signal_id": "s1", "symbol": "QONEUSDT", "direction": "long",
            "timestamp": "2026-12-26T15:58:00+00:00", "horizon_hours": 24,
            "score": 89.4, "fill_status": "PENDING"}
    base.update(kw)
    return base


class RepeatedSignalTest(unittest.TestCase):
    def test_overlapping_same_event(self):
        r = repeated_signal_event_audit(
            [sig(), sig(signal_id="s2",
                        timestamp="2026-12-26T17:58:00+00:00")])
        self.assertEqual(r["independent_event_count"], 1)
        self.assertTrue(r["repeated_signal"])
        self.assertFalse(r["execution_performed"])

    def test_non_overlapping_separate(self):
        r = repeated_signal_event_audit(
            [sig(), sig(signal_id="s2",
                        timestamp="2026-12-28T16:00:00+00:00")])
        self.assertEqual(r["independent_event_count"], 2)

    def test_different_symbol_not_same(self):
        r = repeated_signal_event_audit(
            [sig(), sig(signal_id="s2", symbol="KASUSDT")])
        self.assertEqual(r["independent_event_count"], 2)

    def test_duplicate_signal_id_counted_once(self):
        r = repeated_signal_event_audit([sig(), sig()])
        self.assertEqual(r["signal_count"], 1)

    def test_missing_timestamp_insufficient(self):
        r = repeated_signal_event_audit([sig(timestamp=None)])
        self.assertEqual(r["verdict"], "INSUFFICIENT_DATA")
        self.assertIsNone(r["independent_event_count"])

    def test_no_fill_net_r_none_and_immutable(self):
        rec = sig(fill_status="NO_FILL", net_r={"1h": 0.5})
        before = copy.deepcopy(rec)
        r = repeated_signal_event_audit([rec])
        self.assertIsNone(r["signals"][0]["net_r"])
        self.assertEqual(rec, before)


if __name__ == "__main__":
    unittest.main()
