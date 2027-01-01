"""Cross-exchange diary tests — sirf report, qaida nahi."""
import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from paper_trade_bot import cross_exchange_diary as diary
from paper_trade_bot.data import cross_exchange_check

PKT = timezone(timedelta(hours=5))
NOW = datetime(2027, 1, 1, 10, 19, tzinfo=PKT)
CFG = {"exchange": {"cross_exchange": {
    "confirm_source": "binance", "max_spread_pct": 0.5}}}


def check(symbol="BTCUSDT", passed=True, spread=0.1, code="confirmed",
          attempts=None):
    return {
        "symbol": symbol, "primary_price": 100.0,
        "confirm_source": "binance",
        "confirm_price": 100.1 if passed else None,
        "spread_pct": spread, "max_spread_pct": 0.5,
        "passed": passed, "reason_code": code,
        "reason": "test",
        "attempts": attempts if attempts is not None else [{
            "exchange": "binance", "passed": passed,
            "price": 100.1 if passed else None,
            "spread_pct": spread, "reason_code": code,
            "reason": "test"}],
    }


class CrossExchangeDiaryTests(unittest.TestCase):
    def test_event_pass_fail_aur_attempts(self):
        event = diary.build_event(check(), direction="long", now=NOW)
        self.assertTrue(event["passed"])
        self.assertEqual(event["primary_exchange"], "mexc")
        self.assertEqual(event["attempts"][0]["exchange"], "binance")
        self.assertTrue(event["paper_only"])
        bad = diary.build_event(
            check(passed=False, spread=None,
                  code="not_listed_external"),
            direction="short", now=NOW)
        self.assertEqual(bad["halat"], "fail")
        self.assertIsNone(diary.build_event({"symbol": ""}, now=NOW))

    def test_record_dedupe_kharab_satar(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "events.jsonl"
            first = diary.record(check(), direction="long",
                                 candle_open_time_ms=123,
                                 now=NOW, path=path)
            second = diary.record(check(), direction="long",
                                  candle_open_time_ms=123,
                                  now=NOW, path=path)
            self.assertIsNotNone(first)
            self.assertIsNone(second)
            with path.open("a", encoding="utf-8") as fh:
                fh.write("kharab\n")
            self.assertEqual(len(diary.read_events(path)), 1)

    def test_ginti_exchange_spread_top_fail(self):
        rows = [
            diary.build_event(check(), direction="long", now=NOW),
            diary.build_event(
                check("CAPUSDT", False, None,
                      "not_listed_external", attempts=[
                          {"exchange": "binance", "passed": False,
                           "price": None, "spread_pct": None,
                           "reason_code": "not_listed_external",
                           "reason": "400"},
                          {"exchange": "okx", "passed": False,
                           "price": None, "spread_pct": None,
                           "reason_code": "not_listed_external",
                           "reason": "instrument"}]),
                direction="short", now=NOW - timedelta(hours=2)),
            diary.build_event(
                check("ETHUSDT", False, 0.612,
                      "price_signal_disagreed"),
                direction="long", now=NOW - timedelta(days=2)),
        ]
        result = diary.build_diary(rows, now=NOW)
        self.assertEqual(result["is_ghantay"]["pass"], 1)
        self.assertEqual(result["pichlay_24_ghantay"]["fail"], 1)
        self.assertEqual(result["kul"]["fail"], 2)
        self.assertEqual(result["exchange_wise"]["mexc"]["pass"], 3)
        self.assertEqual(result["exchange_wise"]["binance"]["koshish"], 3)
        self.assertEqual(result["exchange_wise"]["okx"]["fail"], 1)
        self.assertEqual(result["exchange_wise"]["okx"]["na_azmaya"], 2)
        self.assertEqual(result["top_fail_coin"][0]["fail"], 1)
        self.assertEqual(len(result["ghanta_wise_pichlay_48"]), 48)

    def test_check_attempts_binance_fail_okx_pass(self):
        class DS:
            class last:
                close = 100.2
            candles = [last]

        def fetcher(name, symbol, config, **kwargs):
            if name == "binance":
                raise RuntimeError("binance HTTP 400")
            return DS()

        result = cross_exchange_check(
            "BTCUSDT", 100.0, CFG, fetcher=fetcher)
        self.assertTrue(result["passed"])
        self.assertEqual(result["confirm_source"], "okx")
        self.assertEqual(
            [(a["exchange"], a["passed"])
             for a in result["attempts"]],
            [("binance", False), ("okx", True)])

    def test_snapshot_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            snapshot = Path(tmp) / "cross.json"
            events = Path(tmp) / "events.jsonl"
            diary.record(check(), direction="long", now=NOW,
                         path=events)
            with mock.patch.dict(os.environ, {
                    "PAPER_CROSS_EXCHANGE_DIARY_SNAPSHOT": str(snapshot),
                    "PAPER_CROSS_EXCHANGE_DIARY_EVENTS": str(events)}):
                result = diary.write_snapshot(now=NOW)
                saved = json.loads(snapshot.read_text())
            self.assertTrue(saved["paper_only"])
            self.assertEqual(result["kul"]["pass"], 1)
            lines = diary.report_lines(result)
            self.assertIn("Cross-exchange tasdeeq fail diary", lines[0])
            self.assertIn("binance: koshish 1 pass 1 fail 0",
                          "\n".join(lines))

    def test_sample_label(self):
        rows = [diary.build_event(
            check(f"C{i}USDT", False, None, "api_timeout"),
            now=NOW - timedelta(days=1)) for i in range(20)]
        result = diary.build_diary(rows, now=NOW)
        self.assertEqual(result["kul"]["label"], "fail_zyada_ishara")
        self.assertEqual(result["saboot_halat"], "tasdeeq_ishara")


if __name__ == "__main__":
    unittest.main()
