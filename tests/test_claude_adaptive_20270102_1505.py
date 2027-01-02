"""Claude CFO 2027-01-02 15:05: diary live-wiring test.

Ek hi bar_close/coin/timeframe/side dobara aaye to ek hi record;
har candidate par diary_key + failed_gate_count. Sirf logging,
signal/entry qaida nahi badalta. Paper farzi hai.
"""
import json
import os
import tempfile
import unittest

from paper_trade_bot.six_diary_pack import record_scan_event


def _event():
    return {
        "kind": "cohort_check", "paper_only": True,
        "slot_pkt": "2027-01-02T15:00:00+05:00",
        "at_pkt": "2027-01-02T15:01:23+05:00",
        "symbol": "HYPEUSDT", "timeframe_minutes": 60,
        "candidates": [
            {"direction": "long", "failed_gates": ["volume"]},
            {"direction": "short",
             "failed_gates": ["volume", "trend", "rsi"]},
        ],
    }


class DiaryWiringTest(unittest.TestCase):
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

    def test_key_and_gate_fields_written(self):
        self.assertTrue(record_scan_event(_event()))
        cands = self._rows()[0]["candidates"]
        self.assertEqual(
            cands[0]["diary_key"],
            "HYPEUSDT|60m|long|2027-01-02T15:00:00+05:00")
        self.assertEqual(cands[0]["failed_gate_count"], 1)
        self.assertTrue(cands[0]["is_near_miss"])
        self.assertEqual(cands[0]["blocking_gate"], "volume")
        self.assertEqual(cands[1]["failed_gate_count"], 3)
        self.assertFalse(cands[1]["is_near_miss"])
        self.assertIsNone(cands[1]["blocking_gate"])

    def test_same_slot_coin_timeframe_one_record(self):
        # Likhna best-effort hai; ginti mein read dedupe ek record.
        from paper_trade_bot.six_diary_pack import read_events
        self.assertTrue(record_scan_event(_event()))
        self.assertTrue(record_scan_event(_event()))
        rows, kharab = read_events()
        self.assertEqual(len(rows), 1)
        self.assertEqual(kharab, 0)

    def test_different_slot_still_records(self):
        self.assertTrue(record_scan_event(_event()))
        ev = _event()
        ev["slot_pkt"] = "2027-01-02T16:00:00+05:00"
        self.assertTrue(record_scan_event(ev))
        self.assertEqual(len(self._rows()), 2)


if __name__ == "__main__":
    unittest.main()
