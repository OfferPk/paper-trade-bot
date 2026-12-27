"""Best-of-best reset tests — Chief hukm 2026-12-27.

5m scalp entry band, 15m/30m/1H rotation, post-mortem checklist,
flip/revenge cooldown, backtest gate, daily 10->100 out, profit
gate. Sirf farzi paisa.
"""
import json
import tempfile
import unittest
from pathlib import Path
from datetime import datetime, timedelta

from paper_trade_bot.reset import (
    GATE_NAMES, PKT, aggregate, backtest_cohort, backtest_gate,
    check_cohort_exit, check_daily_exit, daily_day, daily_stats,
    entry_checklist, gate_rejection_counts, gate_rejection_line,
    load_daily_target, merge_gate_counts, save_daily_target,
    new_cohorts, new_daily_target, open_cohort_trade, open_daily_trade,
    postmortem_rules, profit_gate, rotation_schedule,
    scalp_entries_enabled, signal_at, summarize_cohort,
    timeframe_for_time, _indicators)

CONFIG = {"reset": {"scalp_entries_enabled": False,
                    "rotation_anchor_pkt": "2026-12-27T13:00:00+05:00",
                    "min_volume_ratio": 3.0, "cost_cap_multiple": 7.0,
                    "flip_cooldown_minutes": 240,
                    "revenge_cooldown_minutes": 120}}
NOW = datetime(2026, 12, 27, 13, 5, tzinfo=PKT)


def sig(**kw):
    base = {"symbol": "BTCUSDT", "strategy": "cohort_15m",
            "timeframe_minutes": 15, "direction": "long",
            "entry": 100.0, "price": 100.0, "stop": 99.0,
            "target": 102.0, "volume_ratio": 3.5,
            "target_distance_pct": 2.0, "stop_distance_pct": 1.0,
            "rsi": 55.0, "candle_open_time_ms": 0}
    base.update(kw)
    if base["direction"] == "short" and "stop" not in kw:
        # Short mein stop oopar, target neechay (trader-library
        # hard qaida: stop sahi simt par lazmi)
        base["stop"], base["target"] = 101.0, 98.0
    return base


def loss(symbol="BTCUSDT", direction="long", minutes_ago=30, pnl=-2.0):
    return {"symbol": symbol, "direction": direction, "pnl": pnl,
            "gross_pnl": pnl + 0.14, "costs": 0.14,
            "exit_reason": "stop", "outcome": "lose",
            "opened_at": (NOW - timedelta(minutes=minutes_ago + 60)
                          ).isoformat(),
            "exit_at": (NOW - timedelta(minutes=minutes_ago)).isoformat(),
            "momentum_5m_pct": 0.5, "volume_ratio_5m": 3.0,
            "stop_distance_pct": 1.0, "leverage": 5, "source": "test",
            "score": None, "tier": None, "regime": None, "rsi": 55}


class TestRotation(unittest.TestCase):
    def test_rotation_tartib_pkt(self):
        self.assertIsNone(timeframe_for_time(
            datetime(2026, 12, 27, 12, 59, tzinfo=PKT), CONFIG))
        self.assertEqual(timeframe_for_time(
            datetime(2026, 12, 27, 13, 0, tzinfo=PKT), CONFIG), 15)
        self.assertEqual(timeframe_for_time(
            datetime(2026, 12, 27, 14, 30, tzinfo=PKT), CONFIG), 30)
        self.assertEqual(timeframe_for_time(
            datetime(2026, 12, 27, 15, 0, tzinfo=PKT), CONFIG), 60)
        self.assertEqual(timeframe_for_time(
            datetime(2026, 12, 27, 16, 0, tzinfo=PKT), CONFIG), 15)
        rows = rotation_schedule(NOW, hours=3, config=CONFIG)
        self.assertEqual([r["label"] for r in rows],
                         ["15m", "30m", "60m"])
        self.assertIn("PKT", rows[0]["at_pkt"])


class TestChecklist(unittest.TestCase):
    def test_scalp_entry_band(self):
        self.assertFalse(scalp_entries_enabled(CONFIG))
        check = entry_checklist(sig(strategy="scalp_5m"), [], CONFIG,
                                now=NOW)
        self.assertFalse(check["allowed"])
        self.assertTrue(any("scalp entry band" in b
                            for b in check["blocks"]))

    def test_flip_cooldown_block(self):
        check = entry_checklist(sig(direction="short"), [loss()], CONFIG,
                                now=NOW)
        self.assertFalse(check["allowed"])
        self.assertTrue(any("flip" in b for b in check["blocks"]))

    def test_revenge_cooldown_block(self):
        check = entry_checklist(sig(direction="long"), [loss()], CONFIG,
                                now=NOW)
        self.assertFalse(check["allowed"])
        self.assertTrue(any("revenge" in b for b in check["blocks"]))

    def test_cooldown_guzar_jaye_to_allow(self):
        old = loss(minutes_ago=300)
        check = entry_checklist(sig(direction="short"), [old], CONFIG,
                                now=NOW)
        self.assertTrue(check["allowed"], check["blocks"])

    def test_volume_aur_cost_cap_block(self):
        self.assertFalse(entry_checklist(
            sig(volume_ratio=2.9), [], CONFIG, now=NOW)["allowed"])
        self.assertFalse(entry_checklist(
            sig(target_distance_pct=0.5), [], CONFIG, now=NOW)["allowed"])

    def test_postmortem_rules(self):
        rules = postmortem_rules([loss()], CONFIG)
        self.assertTrue(any(r["lesson"] == "flip_reentry"
                            for r in rules))
        self.assertTrue(all("amal" in r for r in rules))


class TestGateProfit(unittest.TestCase):
    def test_backtest_gate_pass_fail(self):
        good_oos = {"closed": 40, "gross_profit_factor": 1.4,
                    "net_profit_factor": 1.2}
        good_full = {"expectancy": 0.1}
        self.assertTrue(backtest_gate(good_oos, good_full,
                                      CONFIG)["passed"])
        bad = backtest_gate({"closed": 40, "gross_profit_factor": 0.9,
                             "net_profit_factor": 0.8},
                            {"expectancy": -1.0}, CONFIG)
        self.assertFalse(bad["passed"])
        self.assertEqual(len(bad["reasons"]), 3)
        small = backtest_gate({"closed": 5, "gross_profit_factor": 2.0,
                               "net_profit_factor": 2.0},
                              good_full, CONFIG)
        self.assertFalse(small["passed"])

    def test_profit_gate_haar_wala_band(self):
        trades = [{"outcome": "lose", "pnl": -1.0, "gross_pnl": -0.9,
                   "costs": 0.1, "exit_reason": "stop",
                   "direction": "long", "exit_at_ms": i}
                  for i in range(10)]
        gate = profit_gate(trades, CONFIG, label="15m cohort")
        self.assertFalse(gate["allowed"])
        self.assertTrue(profit_gate(trades[:3], CONFIG)["allowed"])


def make_candles(n=400, start_ms=0):
    """Uptrend + pullback reclaim wali synthetic 15m candles."""
    candles = []
    price = 100.0
    for i in range(n):
        price *= 1.001
        vol = 100.0
        candles.append({"symbol": "BTCUSDT",
                        "open_time_ms": start_ms + i * 900_000,
                        "open": price, "high": price * 1.002,
                        "low": price * 0.998, "close": price,
                        "volume": vol})
    return candles


class TestBacktest(unittest.TestCase):
    def test_aggregate_mukammal_bucket(self):
        candles = make_candles(8)
        agg = aggregate(candles, 2)
        self.assertEqual(len(agg), 4)
        self.assertEqual(agg[0]["volume"], 200.0)

    def test_backtest_fees_aur_lookahead(self):
        candles = make_candles(600)
        # Aakhri candle extreme ho to pehle signal nahi badalna chahiye
        bt1 = backtest_cohort(candles, 15, CONFIG)
        candles2 = [dict(c) for c in candles]
        candles2[-1] = {**candles2[-1], "close": candles2[-1]["close"] * 2,
                        "high": candles2[-1]["high"] * 2}
        bt2 = backtest_cohort(candles2, 15, CONFIG)
        early1 = [t for t in bt1["trades"]
                  if t["opened_at_ms"] < candles[-10]["open_time_ms"]]
        early2 = [t for t in bt2["trades"]
                  if t["opened_at_ms"] < candles[-10]["open_time_ms"]]
        self.assertEqual(early1, early2)
        for t in bt1["trades"]:
            self.assertGreater(t["costs"], 0)
            self.assertAlmostEqual(t["gross_pnl"] - t["costs"],
                                   t["pnl"], places=4)

    def test_summarize_gross_net_alag(self):
        trades = [{"outcome": "win", "pnl": 1.0, "gross_pnl": 1.14,
                   "costs": 0.14, "exit_reason": "target",
                   "direction": "long", "exit_at_ms": 1},
                  {"outcome": "lose", "pnl": -1.14, "gross_pnl": -1.0,
                   "costs": 0.14, "exit_reason": "stop",
                   "direction": "short", "exit_at_ms": 2}]
        s = summarize_cohort(trades)
        self.assertEqual(s["closed"], 2)
        self.assertAlmostEqual(s["gross_pnl"], 0.14)
        self.assertAlmostEqual(s["costs"], 0.28)
        self.assertAlmostEqual(s["net_pnl"], -0.14)
        self.assertGreater(s["gross_profit_factor"],
                           s["net_profit_factor"])


class TestCohortDaily(unittest.TestCase):
    def test_cohort_open_exit_alag_ginti(self):
        cohorts = new_cohorts(CONFIG)
        opened = open_cohort_trade(cohorts, sig(), [], CONFIG, now=NOW)
        self.assertIsNotNone(opened)
        self.assertEqual(opened["timeframe_label"], "15m")
        candles = [{"open_time_ms": 900_000, "open": 100.5,
                    "high": 102.5, "low": 100.0, "close": 102.0,
                    "volume": 100.0}]
        closed = check_cohort_exit(cohorts, 15, candles,
                                   now=NOW + timedelta(minutes=30))
        self.assertEqual(closed["outcome"], "win")
        self.assertGreater(closed["gross_pnl"], closed["pnl"])
        self.assertEqual(len(cohorts["cohorts"]["15m"]["closed_trades"]), 1)
        self.assertEqual(len(cohorts["cohorts"]["30m"]["closed_trades"]), 0)

    def test_daily_target_out_aur_loss_out(self):
        daily = new_daily_target()
        day = daily_day(daily, NOW)
        day["balance"] = 60.0
        opened = open_daily_trade(daily, sig(), [], CONFIG, now=NOW)
        self.assertIsNotNone(opened)
        self.assertEqual(opened["margin"], 60.0)
        candles = [{"open_time_ms": 900_000, "open": 100.5,
                    "high": 102.5, "low": 100.0, "close": 102.0,
                    "volume": 100.0}]
        closed = check_daily_exit(daily, candles,
                                  now=NOW + timedelta(minutes=30))
        # 60 margin 20x notional 1200, +2% gross 24, balance 84 ke qareeb
        self.assertGreater(closed["day_balance_after"], 80)
        # Target hit: balance 100 se oopar band ho to din out
        daily2 = new_daily_target()
        day2 = daily_day(daily2, NOW)
        day2["balance"] = 90.0
        open_daily_trade(daily2, sig(), [], CONFIG, now=NOW)
        closed2 = check_daily_exit(daily2, candles,
                                   now=NOW + timedelta(minutes=30))
        self.assertEqual(closed2["day_status"], "target_hit")
        self.assertIsNone(open_daily_trade(daily2, sig(), [], CONFIG,
                                           now=NOW))
        stats = daily_stats(daily2)
        self.assertEqual(stats["days_target_hit"], 1)

    def test_daily_record_disk_par_mehfooz(self):
        # Chief haan 2026-12-27 14:16 PKT: save tartib theek,
        # din record disk par mehfooz, days {} nahi rehta.
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "daily_target.json"
            daily = new_daily_target()
            self.assertEqual(daily["days"], {})
            save_daily_target(path, daily, now=NOW)
            on_disk = json.loads(path.read_text(encoding="utf-8"))
            self.assertIn("2026-12-27", on_disk["days"])
            self.assertEqual(
                on_disk["days"]["2026-12-27"]["balance"], 10.0)
            self.assertEqual(
                on_disk["days"]["2026-12-27"]["status"], "active")
            reloaded = load_daily_target(path)
            self.assertEqual(
                reloaded["days"]["2026-12-27"]["start_balance"], 10.0)
            # Atomic write: tmp file peeche nahi rehti
            self.assertEqual(list(Path(td).glob("*.tmp")), [])
            # Dobara save purani file saaf badalta hai
            daily["days"]["2026-12-27"]["balance"] = 12.5
            save_daily_target(path, daily, now=NOW)
            self.assertEqual(
                load_daily_target(path)["days"]["2026-12-27"]
                ["balance"], 12.5)
            self.assertEqual(list(Path(td).glob("*.tmp")), [])

    def test_daily_loss_floor_out(self):
        daily = new_daily_target()
        day = daily_day(daily, NOW)
        day["balance"] = 6.0
        open_daily_trade(daily, sig(), [], CONFIG, now=NOW)
        candles = [{"open_time_ms": 900_000, "open": 99.5,
                    "high": 99.6, "low": 98.5, "close": 99.0,
                    "volume": 100.0}]
        closed = check_daily_exit(daily, candles,
                                  now=NOW + timedelta(minutes=30))
        self.assertEqual(closed["day_status"], "loss_out")


class TestGateRejectionCounter(unittest.TestCase):
    """Chief haan: per-gate counter sirf tashkhees, qaida nahi badla."""

    def test_volume_gate_exact_ginti(self):
        # Volume ratio 1.0 (<3): dono simtain volume gate par rukti hain
        candles = make_candles(300)
        ind = _indicators(candles)
        counts = gate_rejection_counts(
            candles, ind, len(candles) - 1, 15, CONFIG,
            entry_override=candles[-1]["close"])
        self.assertEqual(counts["volume"], 2)
        self.assertEqual(sum(counts.values()), 2)
        self.assertIsNone(signal_at(
            candles, ind, len(candles) - 1, 15, CONFIG,
            entry_override=candles[-1]["close"]))

    def test_data_tayyar_nahi_exact(self):
        candles = make_candles(100)
        ind = _indicators(candles)
        counts = gate_rejection_counts(
            candles, ind, len(candles) - 1, 15, CONFIG,
            entry_override=candles[-1]["close"])
        self.assertEqual(counts["data_not_ready"], 2)
        self.assertEqual(sum(counts.values()), 2)

    def test_signal_aur_ginti_mel_khati_hai(self):
        # Har index par: signal hai to signal ginti >=1, nahi to 0;
        # kul jod hamesha 2. Qaida nahi badla is ka saboot.
        candles = make_candles(600)
        for j in range(0, 600, 37):
            candles[j] = {**candles[j], "volume": 500.0}
        ind = _indicators(candles)
        for i in range(210, 599):
            counts = gate_rejection_counts(candles, ind, i, 15, CONFIG)
            self.assertEqual(sum(counts.values()), 2, i)
            self.assertEqual(set(counts), set(GATE_NAMES))
            sig = signal_at(candles, ind, i, 15, CONFIG)
            self.assertEqual(sig is not None, counts["signal"] >= 1, i)

    def test_merge_aur_summary_line_exact(self):
        total = {}
        merge_gate_counts(total, {"volume": 2, "signal": 0})
        merge_gate_counts(total, {"volume": 1, "trend": 1})
        self.assertEqual(total["volume"], 3)
        self.assertEqual(total["trend"], 1)
        line = gate_rejection_line(15, coins=10, data_fail=1,
                                   counts=total)
        self.assertIn("Gate diagnostic 15m", line)
        self.assertIn("coin 10 data_fail 1 direction_check 4", line)
        self.assertIn("volume>=3=3", line)
        self.assertIn("trend_ema50_200=1", line)
        self.assertIn("signal=0", line)


if __name__ == "__main__":
    unittest.main()
