"""Claude Report #32: fetch_okx_15m fixed end_ms freeze test."""
import io
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from paper_trade_bot.reset import fetch_okx_15m  # noqa: E402

STEP = 15 * 60 * 1000
END = 1_767_225_600_000  # koi band-candle boundary


def row(ts):
    return [str(ts), "1", "2", "0.5", "1.5", "10", "0", "0", "1"]


class FakeOpener:
    """Do safhay: pehla END ke aas paas, doosra purana; overlap ek candle."""

    def __init__(self):
        self.pages = [
            # END par band honay wali (ts=END-STEP) durust; ts=END wali
            # END ke baad band hoti hai, nahi aani chahiye.
            [row(END), row(END - STEP), row(END - 2 * STEP)],
            [row(END - 2 * STEP), row(END - 3 * STEP)],  # overlap duplicate
            [],
        ]
        self.calls = 0

    def __call__(self, request, timeout=30):
        page = self.pages[min(self.calls, len(self.pages) - 1)]
        self.calls += 1
        return io.BytesIO(json.dumps({"data": page}).encode())


class TestFixedEndMs(unittest.TestCase):
    def test_no_candle_closes_after_end_and_no_duplicates_or_gaps(self):
        with patch("paper_trade_bot.reset.time.sleep", lambda *_: None):
            candles = fetch_okx_15m("BTCUSDT", days=1,
                                    opener=FakeOpener(), end_ms=END)
        times = [c["open_time_ms"] for c in candles]
        self.assertEqual(times, [END - 3 * STEP, END - 2 * STEP,
                                 END - STEP])
        self.assertTrue(all(t + STEP <= END for t in times))
        self.assertEqual(len(times), len(set(times)))
        gaps = [b - a for a, b in zip(times, times[1:])]
        self.assertTrue(all(g == STEP for g in gaps))


if __name__ == "__main__":
    unittest.main()
