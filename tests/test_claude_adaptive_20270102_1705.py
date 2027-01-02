"""Claude CFO 2027-01-02 17:05: diary key asal candle close se.

60m ki same candle do scans mein aaye to ek record (write-side
dedupe); 15m ke 16:00 aur 16:30 close do alag records; same key
par values alag hon to diary_conflict log, purana record mehfooz.
Sirf logging, signal/entry qaida nahi badalta. Paper farzi hai.
"""
import json
import os
import tempfile
import unittest

from paper_trade_bot.six_diary_pack import read_events, record_scan_event


def _event(tf=60, bar_close="2027-01-02T15:00:00+05:00",
           slot="2027-01-02T15:00:00+05:00", gates=("volume",)):
    return {
        "kind": "cohort_check", "paper_only": True,
        "slot_pkt": slot, "signal_bar_close_at": bar_close,
        "at_pkt": "2027-01-02T15:01:23+05:00",
        "symbol": "HYPEUSDT", "timeframe_minutes": tf,
        "candidates": [
            {"direction": "long", "failed_gates": list(gates)},
            {"direction": "short", "failed_gates": ["volume", "trend"]},
        ],
    }


class DiaryBarCloseKeyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "events.jsonl")
        os.environ["PAPER_SIX_DIARY_EVENTS"] = self.path

    def tearDown(self):
        os.environ.pop("PAPER_SIX_DIARY_EVENTS", None)
        self.tmp.cleanup()

    def _rows(self):
        with open(self.path, encoding="utf-8") as fh:
            return [json.loads(l) for l in fh if l.strip()]

    def test_same_60m_candle_two_scans_one_record(self):
        self.assertTrue(record_scan_event(_event()))
        self.assertTrue(record_scan_event(_event()))
        self.assertEqual(len(self._rows()), 1)
        rows, kharab = read_events()
        self.assertEqual((len(rows), kharab), (1, 0))

    def test_15m_1600_and_1630_two_records(self):
        slot = "2027-01-02T16:00:00+05:00"
        self.assertTrue(record_scan_event(_event(
            tf=15, bar_close="2027-01-02T16:00:00+05:00", slot=slot)))
        self.assertTrue(record_scan_event(_event(
            tf=15, bar_close="2027-01-02T16:30:00+05:00", slot=slot)))
        self.assertEqual(len(self._rows()), 2)
        rows, kharab = read_events()
        self.assertEqual((len(rows), kharab), (2, 0))
        keys = [c["diary_key"] for r in rows for c in r["candidates"]]
        self.assertIn("HYPEUSDT|15m|long|2027-01-02T16:30:00+05:00",
                      keys)

    def test_same_key_different_values_conflict_logged(self):
        self.assertTrue(record_scan_event(_event()))
        self.assertTrue(record_scan_event(
            _event(gates=("volume", "rsi"))))
        rows = self._rows()
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1]["kind"], "diary_conflict")
        self.assertEqual(
            rows[1]["conflict_keys"],
            ["HYPEUSDT|60m|long|2027-01-02T15:00:00+05:00"])
        read, kharab = read_events()
        self.assertEqual((len(read), kharab), (1, 0))


if __name__ == "__main__":
    unittest.main()
