"""Market breadth diary tests — sirf report, qaida nahi badalta."""
import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from paper_trade_bot import market_breadth as breadth

PKT = timezone(timedelta(hours=5))
NOW = datetime(2026, 12, 31, 22, 42, tzinfo=PKT)


def candles(symbol, trend, n=80, start=100.0):
    out = []
    price = start
    for i in range(n):
        price *= 1 + trend
        out.append({"symbol": symbol, "open": price,
                    "high": price * 1.001, "low": price * 0.999,
                    "close": price, "volume": 100,
                    "open_time_ms": 1_700_000_000_000 + i * 3_600_000})
    return out


def universe(down=8, up=2):
    data = {}
    for i in range(down):
        data[f"DOWN{i}USDT"] = candles(f"DOWN{i}USDT", -0.002)
    for i in range(up):
        data[f"UP{i}USDT"] = candles(f"UP{i}USDT", 0.002)
    data["BTCUSDT"] = candles("BTCUSDT", -0.002)
    return data


class MarketBreadthTests(unittest.TestCase):
    def test_girti_market_regime(self):
        snap = breadth.compute_breadth(universe(), 60, now=NOW)
        self.assertEqual(snap["coins"], 11)
        self.assertEqual(snap["neechay_coins"], 9)
        self.assertGreaterEqual(snap["neechay_pct"], 70)
        self.assertLessEqual(snap["median_harkat_4candle_pct"], -0.30)
        self.assertEqual(snap["regime"], "girti_market")
        self.assertTrue(snap["girti_market"])
        self.assertIsNotNone(snap["btc_harkat_4candle_pct"])
        self.assertEqual(snap["sma50_se_neechay_pct"], 81.8)
        self.assertTrue(snap["paper_only"])

    def test_barhti_aur_mili_juli_regime(self):
        up = {f"UP{i}USDT": candles(f"UP{i}USDT", 0.002)
              for i in range(10)}
        snap = breadth.compute_breadth(up, 15, now=NOW)
        self.assertEqual(snap["regime"], "barhti_market")
        mixed = universe(down=4, up=5)
        snap = breadth.compute_breadth(mixed, 15, now=NOW)
        self.assertIn(snap["regime"], ("mili_juli", "mazboot",
                                       "kamzor"))
        self.assertEqual(breadth.compute_breadth({}, 60, now=NOW)
                         ["regime"], "data_nahi")
        self.assertEqual(breadth.regime_label(None, None),
                         "data_nahi")

    def test_lookahead_nahi_signal_candle_tak(self):
        # Claude CFO 2027-01-02 19:05: danger signal aakhri band
        # candle par banta hai, breadth bhi wohi candle par — ek
        # candle peechay nahi. Us se aagay ki candle data mein hai
        # hi nahi, is liye lookahead nahi.
        data = universe()
        snap = breadth.compute_breadth(data, 60, now=NOW)
        last_open_ms = data["BTCUSDT"][-1]["open_time_ms"]
        expected_close = datetime.fromtimestamp(
            (last_open_ms + 3_600_000) / 1000, tz=PKT).isoformat()
        self.assertEqual(snap["signal_candle_close_at_pkt"],
                         expected_close)
        self.assertEqual(snap["regime"], "girti_market")

    def test_record_dedupe_aur_kharab_skip(self):
        snap = breadth.compute_breadth(universe(), 60, now=NOW)
        trade = {"symbol": "XRPUSDT",
                 "skill": "falling_market_short",
                 "direction": "short", "timeframe_minutes": 60,
                 "entry": 0.7437,
                 "opened_at_pkt": NOW.isoformat()}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "events.jsonl"
            first = breadth.record_event(
                "entry", trade, snap, now=NOW, path=path)
            second = breadth.record_event(
                "entry", trade, snap, now=NOW, path=path)
            self.assertIsNotNone(first)
            self.assertIsNone(second)
            with path.open("a", encoding="utf-8") as fh:
                fh.write("kharab satar\n")
            rows = breadth.read_events(path)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["regime"], "girti_market")
        self.assertIsNone(breadth.build_event(
            "entry", {"symbol": "XRPUSDT"}, snap, now=NOW))

    def test_outcome_join_regime_wise(self):
        snap = breadth.compute_breadth(universe(), 60, now=NOW)
        trade = {"symbol": "XRPUSDT",
                 "skill": "falling_market_short",
                 "direction": "short", "timeframe_minutes": 60,
                 "entry": 0.7437, "opened_at_pkt": NOW.isoformat(),
                 "outcome": "win", "pnl": 2.0}
        event = breadth.build_event("entry", trade, snap, now=NOW)
        purani = {"symbol": "AEROUSDT",
                  "skill": "liquidity_sweep_divergence",
                  "direction": "long", "timeframe_minutes": 60,
                  "opened_at_pkt": "2026-12-29T15:57:15+05:00",
                  "outcome": "win", "pnl": 4.576311}
        diary = breadth.build_diary(
            [event], danger={"closed_trades": [trade, purani],
                             "open_trade": None}, now=NOW)
        girti = diary["band_trade_outcome_regime_wise"][
            "girti_market"]
        self.assertEqual(diary["kul_entry_snapshot"], 1)
        self.assertEqual(girti["band"], 1)
        self.assertEqual(girti["win"], 1)
        self.assertEqual(girti["net_pnl"], 2.0)
        self.assertEqual(diary["bina_snapshot_band_trade"], 1)
        self.assertEqual(diary["saboot_halat"],
                         "abhi_sample_kam_saboot_nahi")
        lines = breadth.report_lines(diary)
        self.assertIn("Danger market breadth diary", lines[0])
        self.assertIn("girti_market: candidate 0 entry 1 band 1",
                      "\n".join(lines))

    def test_counter_breadth_xrp_short_10_10_oopar(self):
        up = {f"UP{i}USDT": candles(f"UP{i}USDT", 0.002)
              for i in range(10)}
        snap = breadth.compute_breadth(up, 15, now=NOW)
        self.assertEqual(snap["oopar_coins"], 10)
        self.assertEqual(snap["oopar_pct"], 100.0)
        trade = {"symbol": "XRPUSDT",
                 "skill": "falling_market_short",
                 "direction": "short", "timeframe_minutes": 15,
                 "entry": 0.7202, "opened_at_pkt": NOW.isoformat(),
                 "market_breadth": snap}
        event = breadth.build_event("entry", trade, snap, now=NOW)
        self.assertTrue(event["counter_breadth"])
        self.assertEqual(event["breadth_alignment"],
                         "counter_breadth")
        diary = breadth.build_diary(
            [event], danger={"closed_trades": [],
                             "open_trade": trade}, now=NOW)
        self.assertEqual(
            diary["entry_alignment_wise"]["counter_breadth"], 1)
        self.assertTrue(diary["khuli_trade"]["counter_breadth"])
        self.assertIn("counter_breadth=True",
                      "\n".join(breadth.report_lines(diary)))
        # Long usi breadth mein counter nahi.
        self.assertFalse(breadth.breadth_alignment(
            "long", snap)["counter_breadth"])

    def test_counter_summary_raw_ratio_ledger_column(self):
        up = {f"UP{i}USDT": candles(f"UP{i}USDT", 0.002)
              for i in range(10)}
        snap = breadth.compute_breadth(up, 15, now=NOW)
        self.assertEqual(snap["raw_ratio"], "10/10 up · 0/10 down")
        self.assertEqual(breadth.breadth_raw_ratio(snap),
                         "10/10 up · 0/10 down")
        # Missing/impossible counts: andaza nahi, None.
        self.assertIsNone(breadth.breadth_raw_ratio({}))
        self.assertIsNone(breadth.breadth_raw_ratio(
            {"coins": 10, "oopar_coins": 11, "neechay_coins": 0}))
        counter_trade = {
            "symbol": "XRPUSDT", "skill": "falling_market_short",
            "direction": "short", "timeframe_minutes": 15,
            "opened_at_pkt": NOW.isoformat(), "outcome": "lose",
            "gross_pnl": -4.0, "costs": 0.7, "pnl": -4.7,
            "market_breadth": snap}
        aligned_trade = {
            "symbol": "ETHUSDT", "skill": "x", "direction": "long",
            "timeframe_minutes": 15,
            "opened_at_pkt": NOW.isoformat(), "outcome": "win",
            "gross_pnl": 3.0, "costs": 0.7, "pnl": 2.3,
            "market_breadth": snap}
        purani = {"symbol": "AEROUSDT", "skill": "y",
                  "direction": "long",
                  "opened_at_pkt": "2026-12-29T15:57:15+05:00",
                  "outcome": "win", "gross_pnl": 4.7,
                  "costs": 0.17, "pnl": 4.53}
        event = breadth.build_event(
            "entry", counter_trade, snap, now=NOW)
        self.assertEqual(event["breadth_raw_ratio"],
                         "10/10 up · 0/10 down")
        diary = breadth.build_diary(
            [event], danger={
                "closed_trades": [counter_trade, aligned_trade,
                                  purani],
                "open_trade": counter_trade}, now=NOW)
        cs = diary["counter_breadth_summary"]
        self.assertEqual(cs["entry_counter"], 1)
        self.assertTrue(cs["khuli_counter"])
        self.assertEqual(cs["khuli_raw_ratio"],
                         "10/10 up · 0/10 down")
        self.assertEqual(cs["band_counter"]["band"], 1)
        self.assertEqual(cs["band_counter"]["gross_pnl"], -4.0)
        self.assertEqual(cs["band_counter"]["costs"], 0.7)
        self.assertEqual(cs["band_counter"]["net_pnl"], -4.7)
        self.assertEqual(cs["band_counter"]["lose_ratio_pct"], 100.0)
        self.assertEqual(
            cs["expectancy_farq_counter_minus_aligned"], -7.0)
        self.assertEqual(cs["sample_halat"], "kam_sample")
        ledger = {r["symbol"]: r
                  for r in diary["band_trade_ledger"]}
        self.assertEqual(ledger["XRPUSDT"]["breadth_raw_ratio"],
                         "10/10 up · 0/10 down")
        self.assertTrue(ledger["XRPUSDT"]["counter_breadth"])
        # Bina snapshot: raw ratio andazay se nahi banta.
        self.assertIsNone(ledger["AEROUSDT"]["breadth_raw_ratio"])
        self.assertEqual(ledger["AEROUSDT"]["breadth_alignment"],
                         "breadth_data_nahi")
        self.assertIn("counter-breadth: candidate 0 entry 1",
                      "\n".join(breadth.report_lines(diary)))

    def test_snapshot_atomic_aur_scan_safe(self):
        with tempfile.TemporaryDirectory() as tmp:
            snapshot = Path(tmp) / "market-breadth.json"
            events = Path(tmp) / "events.jsonl"
            with mock.patch.dict(os.environ, {
                    "PAPER_MARKET_BREADTH_SNAPSHOT": str(snapshot),
                    "PAPER_MARKET_BREADTH_EVENTS": str(events)}):
                diary = breadth.write_snapshot(now=NOW)
                saved = json.loads(
                    snapshot.read_text(encoding="utf-8"))
            self.assertTrue(saved["paper_only"])
            self.assertIn("entry_regime_wise", saved)
            self.assertEqual(
                diary["warning"].split(".")[0],
                "Sirf report hai, trade qaida nahi badalta")
            # Recording fail ho to exception nahi, None aata hai.
            bad = Path(tmp) / "folder" / "events.jsonl"
            bad.parent.mkdir()
            bad.mkdir()
            snap = breadth.compute_breadth(universe(), 60, now=NOW)
            self.assertIsNone(breadth.record_event(
                "entry",
                {"symbol": "XRPUSDT", "skill": "x",
                 "opened_at_pkt": NOW.isoformat()},
                snap, now=NOW, path=bad))


if __name__ == "__main__":
    unittest.main()
