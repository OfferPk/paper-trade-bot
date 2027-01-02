import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from paper_trade_bot.limit_market_shadow import (
    build_report, evaluate_window, read_intents, record_intent,
    report_lines, resolve_pending, write_snapshot)

PKT = timezone(timedelta(hours=5))
NOW = datetime(2027, 1, 2, 13, 1, tzinfo=PKT)
START_MS = int(NOW.timestamp() * 1000)


def depth_event(direction="long", status="ok", key="k1"):
    return {
        "dedupe_key": key, "at_pkt": NOW.isoformat(),
        "source": "cohort_15m", "symbol": "BTCUSDT",
        "direction": direction, "timeframe_minutes": 15,
        "entry": 100.5, "trade_notional_usdt": 500.0,
        "status": status,
        "metrics": {"best_bid": 100.0, "best_ask": 101.0,
                    "mid_price": 100.5,
                    "bid_ask_spread_bps": 99.5}
        if status == "ok" else None,
        "error": None if status == "ok" else "timeout",
    }


def trade(price, offset_s, qty=1.0):
    return {"price": price, "qty": qty,
            "time_ms": START_MS + int(offset_s * 1000)}


class LimitMarketShadowTests(unittest.TestCase):
    def test_intent_reuses_depth_no_extra_call(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            intent = record_intent(depth_event(), root=root)
            self.assertEqual(intent["status"], "pending")
            self.assertEqual(intent["limit_price"], 100.0)
            self.assertEqual(intent["best_ask"], 101.0)
            self.assertEqual(intent["mid_price"], 100.5)
            # qeemat bachat: (100.5-100)/100.5*500
            self.assertAlmostEqual(intent["price_saving_usdt"],
                                   2.487562, places=5)
            # wohi signal dobara = duplicate, dohra record nahi
            again = record_intent(depth_event(), root=root)
            self.assertTrue(again["duplicate_skip"])
            rows, _ = read_intents(root)
            self.assertEqual(len(rows), 1)
            # short limit = best_ask
            short = record_intent(
                depth_event("short", key="k2"), root=root)
            self.assertEqual(short["limit_price"], 101.0)

    def test_book_fail_unfilled_nahi_gina(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            intent = record_intent(
                depth_event(status="fail"), root=root)
            self.assertEqual(intent["status"], "book_unavailable")
            report = build_report(root, now=NOW)
            self.assertEqual(
                report["capture"]["status_wise"]
                ["book_unavailable"], 1)
            self.assertEqual(report["capture"]["resolved"], 0)

    def test_trade_through_fill_touch_unfilled(self):
        with tempfile.TemporaryDirectory() as td:
            intent = record_intent(depth_event(), root=Path(td))
            filled = evaluate_window(
                intent, [trade(100.4, 5), trade(99.9, 20, qty=2)])
            self.assertEqual(filled["status"], "filled_through")
            self.assertEqual(filled["first_through_offset_s"], 20.0)
            self.assertGreater(filled["saving_usdt"], 2.48)
            # sirf touch (qeemat limit tak aayi, neechay nahi)
            # = unfilled, optimistic fill nahi
            touch = evaluate_window(
                intent, [trade(100.4, 5), trade(100.0, 30)])
            self.assertEqual(touch["status"],
                             "touch_only_unfilled")
            self.assertEqual(touch["saving_usdt"], 0.0)
            missed = evaluate_window(intent, [trade(101.0, 10)])
            self.assertEqual(missed["status"], "unfilled_missed")
            self.assertGreater(missed["window_end_move_bps"], 0)
            none = evaluate_window(intent, [])
            self.assertEqual(none["status"], "unfilled_no_trades")
            # window se bahar trade faisla nahi badalta
            late = evaluate_window(intent, [trade(99.0, 61)])
            self.assertEqual(late["status"], "unfilled_no_trades")

    def test_short_through_mirror(self):
        with tempfile.TemporaryDirectory() as td:
            intent = record_intent(
                depth_event("short"), root=Path(td))
            filled = evaluate_window(intent, [trade(101.2, 10)])
            self.assertEqual(filled["status"], "filled_through")
            touch = evaluate_window(intent, [trade(101.0, 10)])
            self.assertEqual(touch["status"],
                             "touch_only_unfilled")

    def test_resolve_deferred_and_attempt_hadd(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            record_intent(depth_event(), root=root)
            later = NOW + timedelta(minutes=6)
            summary = resolve_pending(
                {}, root=root, now=later,
                fetcher=lambda s, ms, c: [trade(99.9, 15)])
            self.assertEqual(summary["resolved"], 1)
            rows, _ = read_intents(root)
            self.assertEqual(rows[0]["status"], "filled_through")
            # fail honay par pending, 5 koshish baad data_gap
            record_intent(depth_event(key="k9"), root=root)

            def boom(s, ms, c):
                raise RuntimeError("network")
            for _ in range(5):
                resolve_pending({}, root=root, now=later,
                                fetcher=boom)
            rows, _ = read_intents(root)
            k9 = [r for r in rows if r["dedupe_key"] == "k9"][0]
            self.assertEqual(k9["status"], "data_gap")
            self.assertEqual(k9["attempts"], 5)

    def test_band_join_market_vs_limit_expectancy(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "data").mkdir()
            record_intent(depth_event(key="win1"), root=root)
            record_intent(depth_event(key="miss1"), root=root)
            later = NOW + timedelta(minutes=6)
            calls = {"n": 0}

            def fetcher(s, ms, c):
                calls["n"] += 1
                # pehla signal filled, doosra missed
                return [trade(99.9, 15)] if calls["n"] == 1 \
                    else [trade(101.5, 15)]
            resolve_pending({}, root=root, now=later,
                            fetcher=fetcher)
            ledger = {"closed_trades": [
                {"symbol": "BTCUSDT", "pnl": 4.0,
                 "order_book_depth": {"dedupe_key": "win1"}},
                {"symbol": "BTCUSDT", "pnl": 6.0,
                 "order_book_depth": {"dedupe_key": "miss1"}},
            ], "open_trade": None}
            (root / "data" / "danger_skills.json").write_text(
                json.dumps(ledger))
            report = build_report(root, now=later)
            b = report["band_natija"]
            self.assertEqual(b["joined_resolved"], 2)
            self.assertAlmostEqual(
                b["market_expectancy_har_signal"], 5.0)
            # filled: 4 + bachat (~2.59); missed: 0 (mauqa gaya)
            # limit expectancy = (6.59 + 0)/2, market 5.0 se kam
            self.assertAlmostEqual(
                b["hypothetical_limit_expectancy_har_signal"],
                (4.0 + 2.487562 + 0.1) / 2, places=4)
            self.assertLess(b["farq_har_signal"], 0)
            self.assertEqual(b["halat"],
                             "sample_chhota_saboot_nahi")
            lines = report_lines(report)
            self.assertTrue(any("Limit-vs-market" in l
                                for l in lines))

    def test_snapshot_atomic(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            report = write_snapshot(now=NOW, root=root)
            snap = root / "docs" / "library" \
                / "limit-market-shadow.json"
            self.assertTrue(snap.exists())
            saved = json.loads(snap.read_text())
            self.assertEqual(saved["capture"]["kul"], 0)
            self.assertTrue(saved["paper_only"])
            self.assertEqual(len(report["dashboard_lines"]), 3)


if __name__ == "__main__":
    unittest.main()
