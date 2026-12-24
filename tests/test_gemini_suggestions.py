"""Gemini suggestions 2026-12-24 ke tests — qawaid nahi badaltay.

1. BTC regime + correlation logger
2. Shadow rejection tracker (7-din farzi natija)
3. Slippage + fees math
4. Distance-in-ATR metric
"""
import copy
import io
import json
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from paper_trade_bot import indicators
from paper_trade_bot.checklist import ChecklistResult, Point
from paper_trade_bot.cli import cmd_scan_all
from paper_trade_bot.data import Candle, DataSet
from paper_trade_bot.diagnostics import (btc_regime, correlation_matrix,
                                         format_diagnostics)
from paper_trade_bot.ledger import new_ledger, paper_buy, paper_close
from paper_trade_bot.shadow import (load_tracker, new_tracker,
                                    record_rejection, save_tracker,
                                    shadow_stats, update_outcomes)

CONFIG = json.loads((Path(__file__).resolve().parents[1] / "config.json")
                    .read_text(encoding="utf-8"))


def make_dataset(symbol, closes, start=date(2026, 11, 1)):
    candles = []
    prev = closes[0]
    for i, close in enumerate(closes):
        candles.append(Candle(start + timedelta(days=i), symbol, prev,
                              max(prev, close) + 0.5,
                              min(prev, close) - 0.5, close, 1000000.0,
                              source="mexc:mock",
                              fetched_at=datetime.now(timezone.utc).isoformat(),
                              open_time_ms=int(datetime(
                                  2026, 11, 1, tzinfo=timezone.utc
                              ).timestamp() * 1000) + i * 86400000))
        prev = close
    return DataSet(symbol=symbol, candles=candles, source="mexc:mock",
                   fetched_at=candles[-1].fetched_at)


def fail_result(symbol="BTCUSDT", entry=100.0):
    return ChecklistResult(
        symbol=symbol, entry=entry, stop=95.0, target=107.5,
        risk_reward=1.5, risk_amount=5.0, atr=2.0,
        support_low=94.0, support_high=95.0,
        distance_above_support_pct=5.26, distance_in_atr=2.5,
        points=[Point("a", "Trend", False, "ausat neechay"),
                Point("e", "Risk", True, "hadd mein")],
        confirmations=[])


class TestCorrelationRegime(unittest.TestCase):
    def test_correlation_perfect_and_negative(self):
        up = [100 + i for i in range(40)]
        same = [200 + 2 * i for i in range(40)]
        self.assertAlmostEqual(indicators.correlation(up, same), 1.0, places=6)
        wiggle_a = [100, 102, 101, 104, 103, 106, 105, 108] * 5
        wiggle_b = [100, 98, 99, 96, 97, 94, 95, 92] * 5
        self.assertLess(indicators.correlation(wiggle_a, wiggle_b), -0.9)

    def test_correlation_short_data_none(self):
        self.assertIsNone(indicators.correlation([1, 2, 3], [1, 2, 3]))

    def test_btc_regime_downtrend_and_uptrend(self):
        down = make_dataset("BTCUSDT", [200 - i for i in range(60)])
        regime = btc_regime(down, CONFIG)
        self.assertEqual(regime["btc_regime"], "downtrend")
        self.assertFalse(regime["above_sma20"])
        self.assertIsNotNone(regime["atr_pct"])
        up = make_dataset("BTCUSDT", [100 + i for i in range(60)])
        self.assertEqual(btc_regime(up, CONFIG)["btc_regime"], "uptrend")

    def test_correlation_matrix_and_format(self):
        datasets = {
            "BTCUSDT": make_dataset("BTCUSDT", [100 + i for i in range(60)]),
            "ETHUSDT": make_dataset("ETHUSDT", [50 + i * 0.5 for i in range(60)]),
        }
        matrix = correlation_matrix(datasets, 30)
        self.assertEqual(matrix["BTCUSDT"]["BTCUSDT"], 1.0)
        self.assertAlmostEqual(matrix["BTCUSDT"]["ETHUSDT"], 1.0, places=3)
        text = format_diagnostics(btc_regime(datasets["BTCUSDT"], CONFIG), matrix)
        self.assertIn("BTC regime:", text)
        self.assertIn("Correlation BTC", text)
        self.assertIn("trade block nahi", text)


class TestDistanceInAtr(unittest.TestCase):
    def test_metric(self):
        self.assertAlmostEqual(indicators.distance_in_atr(105, 100, 2.0), 2.5)
        self.assertIsNone(indicators.distance_in_atr(105, 100, None))
        self.assertIsNone(indicators.distance_in_atr(105, 100, 0))

    def test_summary_shows_metric(self):
        text = fail_result().summary()
        self.assertIn("distance 2.50 ATR", text)
        self.assertIn("live filter nahi", text)


class TestShadowTracker(unittest.TestCase):
    def test_record_fail_dedupe_and_pass_ignored(self):
        tracker = new_tracker()
        rec = record_rejection(tracker, fail_result(),
                               recorded_at="2026-12-24T17:39:00+05:00",
                               source="mexc", btc_regime="downtrend")
        self.assertIsNotNone(rec)
        self.assertEqual(rec["failed_points"], ["a"])
        self.assertEqual(rec["distance_in_atr"], 2.5)
        # Ek symbol ek din mein ek hi record.
        self.assertIsNone(record_rejection(
            tracker, fail_result(), recorded_at="2026-12-24T20:00:00+05:00",
            source="mexc"))
        passed = fail_result()
        passed.points = [Point("a", "Trend", True, "theek")]
        self.assertIsNone(record_rejection(
            tracker, passed, recorded_at="2026-12-25T20:00:00+05:00",
            source="mexc"))
        self.assertEqual(shadow_stats(tracker)["total"], 1)

    def _tracker_with_record(self):
        tracker = new_tracker()
        record_rejection(tracker, fail_result(),
                         recorded_at="2026-12-24T17:39:00+05:00",
                         source="mexc")
        return tracker

    def test_shadow_would_win_and_would_lose(self):
        tracker = self._tracker_with_record()
        closes = [100.0] * 54 + [108.0]  # 2026-12-25 ko target chhua
        ds = make_dataset("BTCUSDT", closes, start=date(2026, 11, 1))
        # Aakhri candle 2026-12-25, high 108.5 target 107.5 se oopar.
        updated = update_outcomes(tracker, {"BTCUSDT": ds}, CONFIG,
                                  today=date(2026, 12, 25))
        self.assertEqual(len(updated), 1)
        self.assertEqual(updated[0]["outcome"]["result"], "would_win")
        self.assertGreater(updated[0]["outcome"]["hypothetical_pnl"], 0)

        tracker = self._tracker_with_record()
        closes = [100.0] * 54 + [94.0]
        ds = make_dataset("BTCUSDT", closes, start=date(2026, 11, 1))
        updated = update_outcomes(tracker, {"BTCUSDT": ds}, CONFIG,
                                  today=date(2026, 12, 25))
        self.assertEqual(updated[0]["outcome"]["result"], "would_lose")
        self.assertLess(updated[0]["outcome"]["hypothetical_pnl"], 0)

    def test_shadow_time_stop_after_7_days(self):
        tracker = self._tracker_with_record()
        closes = [100.0] * 62  # 2026-12-31 tak, na stop na target
        ds = make_dataset("BTCUSDT", closes, start=date(2026, 11, 1))
        # Candles ki high/low entry ke aas paas rakho taake stop/target
        # na chhue (make_dataset +-0.5 deta hai, theek hai).
        updated = update_outcomes(tracker, {"BTCUSDT": ds}, CONFIG,
                                  today=date(2026, 12, 31))
        self.assertEqual(len(updated), 1)
        self.assertIn("time-stop", updated[0]["outcome"]["exit_reason"])
        # Fees+slippage se farzi natija manfi hoga.
        self.assertLess(updated[0]["outcome"]["hypothetical_pnl"], 0)

    def test_shadow_still_tracking_before_deadline(self):
        tracker = self._tracker_with_record()
        ds = make_dataset("BTCUSDT", [100.0] * 56, start=date(2026, 11, 1))
        updated = update_outcomes(tracker, {"BTCUSDT": ds}, CONFIG,
                                  today=date(2026, 12, 27))
        self.assertEqual(updated, [])
        self.assertEqual(shadow_stats(tracker)["tracking"], 1)

    def test_shadow_save_load_atomic(self):
        tracker = self._tracker_with_record()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "shadow.json"
            save_tracker(path, tracker)
            loaded = load_tracker(path)
            self.assertEqual(len(loaded["records"]), 1)
            self.assertIn("Hindsight bias", loaded["warning"])
            self.assertEqual(list(Path(tmp).glob("*.tmp")), [])


class TestSlippage(unittest.TestCase):
    def _trade_pnl(self, config):
        ledger = new_ledger(1000)
        paper_buy(ledger, config, symbol="BTCUSDT", entry=100.0, stop=98.0,
                  target=103.0, risk_amount=5.0, reason="test",
                  checklist_summary="pass", source="test",
                  entry_date=date(2026, 12, 24))
        trade = paper_close(ledger, config, symbol="BTCUSDT",
                            exit_price=103.0, exit_date=date(2026, 12, 28),
                            exit_reason="target")
        return trade

    def test_slippage_reduces_pnl(self):
        with_slip = self._trade_pnl(CONFIG)
        no_slip_cfg = copy.deepcopy(CONFIG)
        no_slip_cfg["fees"]["slippage_pct"] = 0.0
        without = self._trade_pnl(no_slip_cfg)
        self.assertLess(with_slip["pnl"], without["pnl"])
        self.assertEqual(with_slip["quoted_entry"], 100.0)
        self.assertAlmostEqual(with_slip["entry"], 100.05, places=6)
        self.assertEqual(with_slip["quoted_exit"], 103.0)
        self.assertLess(with_slip["exit"], 103.0)
        self.assertEqual(without["entry"], 100.0)
        self.assertEqual(without["exit"], 103.0)

    def test_config_slippage_default(self):
        self.assertEqual(CONFIG["fees"]["slippage_pct"], 0.05)


class TestScanAllDiagnosticsShadow(unittest.TestCase):
    def test_scan_all_prints_regime_and_records_shadow(self):
        import contextlib

        def fake_fetch(symbol, config, min_bars=1, exchange=None):
            closes = [200 - i * 0.5 + (0.3 if i % 7 else -0.6)
                      for i in range(60)]
            return make_dataset(symbol, closes)

        with tempfile.TemporaryDirectory() as tmp:
            shadow_path = str(Path(tmp) / "shadow.json")

            class Args:
                config = None
                ledger = str(Path(__file__).resolve().parents[1]
                             / "data" / "ledger.json")
                data = None
                symbol = None
                exchange = None
                major_news = False
                market_strong = False
                allow_stale = True
                today = date(2026, 12, 24)
                shadow_file = shadow_path
                no_shadow = False

            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = cmd_scan_all(Args(), fetcher=fake_fetch)
            text = out.getvalue()
            self.assertEqual(code, 0)
            self.assertIn("BTC regime:", text)
            self.assertIn("Correlation BTC", text)
            self.assertIn("distance", text)
            self.assertIn("Shadow tracker:", text)
            tracker = load_tracker(shadow_path)
            self.assertGreater(len(tracker["records"]), 0)
            for rec in tracker["records"]:
                self.assertEqual(rec["status"], "tracking")
                self.assertTrue(rec["failed_points"])


if __name__ == "__main__":
    unittest.main()
