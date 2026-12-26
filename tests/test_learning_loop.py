"""Seekhne wala loop tests (Chief hukm 2026-12-26)."""
import json
import unittest
from pathlib import Path

from paper_trade_bot.learning import (
    build_learning, learning_gate, lesson_summary, normalize_trades,
    pattern_decisions, pattern_scorecard, primary_lesson)
from paper_trade_bot.leverage import leverage_plan

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))


def trade(pnl, mom=0.4, vol=2.5, stop_dist=0.5, leverage=50,
          exit_reason="stop", costs=0.06):
    return {"source": "50x", "symbol": "TIAUSDT", "direction": "long",
            "leverage": leverage, "pnl": pnl,
            "gross_pnl": pnl + costs, "costs": costs,
            "outcome": "win" if pnl > 0 else "lose",
            "exit_reason": exit_reason,
            "opened_at": "2026-12-26T02:00:00+05:00",
            "momentum_5m_pct": mom, "volume_ratio_5m": vol,
            "stop_distance_pct": stop_dist, "target_distance_pct": 0.75,
            "score": None, "tier": None, "regime": None, "rsi": None,
            "holding_minutes": 10}


class TestLessons(unittest.TestCase):
    def test_primary_lessons(self):
        self.assertEqual(primary_lesson(trade(-1, mom=0.2), CONFIG),
                         "kamzor_momentum")
        self.assertEqual(primary_lesson(trade(-1, mom=0.9), CONFIG),
                         "late_entry")
        self.assertEqual(primary_lesson(trade(-1, stop_dist=0.3), CONFIG),
                         "stop_qareeb")
        self.assertEqual(primary_lesson(trade(1, stop_dist=0.3), CONFIG),
                         "jeet_pattern")
        fees = trade(-0.01, costs=0.06)
        fees["gross_pnl"] = 0.05
        self.assertEqual(primary_lesson(fees, CONFIG), "fees")

    def test_lesson_summary_sums_to_total(self):
        rows = [trade(-1, mom=0.2), trade(2), trade(-0.5, stop_dist=0.3)]
        summary = lesson_summary(rows, CONFIG)
        self.assertEqual(sum(b["closed"] for b in summary.values()), 3)
        self.assertAlmostEqual(
            sum(b["net_pnl"] for b in summary.values()), 0.5)


class TestPatternGate(unittest.TestCase):
    def test_block_weak_momentum_half_weak_volume(self):
        rows = ([trade(-2, mom=0.2) for _ in range(6)]
                + [trade(-1, mom=0.7, vol=1.8) for _ in range(6)]
                + [trade(1, mom=0.7, vol=1.8) for _ in range(2)]
                + [trade(1, mom=0.7, vol=3) for _ in range(6)])
        decisions = pattern_decisions(pattern_scorecard(rows), CONFIG)
        self.assertEqual(decisions["momentum:<0.30"]["action"], "block")
        self.assertEqual(decisions["volume:<2"]["action"], "half_size")
        gate = learning_gate({"momentum_5m_pct": 0.2,
                              "volume_ratio_5m": 3}, decisions, CONFIG)
        self.assertEqual(gate["action"], "block")
        gate = learning_gate({"momentum_5m_pct": 0.7,
                              "volume_ratio_5m": 1.8}, decisions, CONFIG)
        self.assertEqual(gate["action"], "half_size")

    def test_overfit_small_sample_note_only(self):
        rows = [trade(-5, mom=0.2) for _ in range(3)]
        decisions = pattern_decisions(pattern_scorecard(rows), CONFIG)
        self.assertEqual(decisions["momentum:<0.30"]["action"],
                         "note_chhota_sample")
        gate = learning_gate({"momentum_5m_pct": 0.2,
                              "volume_ratio_5m": 3}, decisions, CONFIG)
        self.assertEqual(gate["action"], "allow")

    def test_scorecard_updates_with_new_trade(self):
        rows = [trade(1) for _ in range(5)]
        before = pattern_scorecard(rows)["momentum"]["0.30-0.60"]
        after = pattern_scorecard(rows + [trade(-1)])["momentum"]["0.30-0.60"]
        self.assertEqual(before["closed"], 5)
        self.assertEqual(after["closed"], 6)
        self.assertAlmostEqual(after["net_pnl"], before["net_pnl"] - 1)


class TestCostCap(unittest.TestCase):
    def _signal(self, target):
        return {"symbol": "BTCUSDT", "price": 100.0, "stop": 99.5,
                "target": target, "direction": "long", "passed": True}

    def test_target_must_cover_costs_five_times(self):
        # Round-trip cost 0.14%, 5 guna = 0.70% target lazmi
        plan = leverage_plan(self._signal(100.6), 10.0, 50, CONFIG)
        self.assertFalse(plan["eligible"])
        plan = leverage_plan(self._signal(100.8), 10.0, 50, CONFIG)
        self.assertTrue(plan["eligible"], plan["reasons"])

    def test_half_size_scale_never_increases(self):
        sig = self._signal(100.8)
        full = leverage_plan(sig, 10.0, 50, CONFIG)
        sig["learning_size_scale"] = 0.5
        half = leverage_plan(sig, 10.0, 50, CONFIG)
        self.assertAlmostEqual(half["margin"], full["margin"] / 2)
        sig["learning_size_scale"] = 3.0
        capped = leverage_plan(sig, 10.0, 50, CONFIG)
        self.assertAlmostEqual(capped["margin"], full["margin"])


class TestRealLedgers(unittest.TestCase):
    def test_counts_match_ledgers(self):
        challenge = json.loads((ROOT / "data/challenge_10_to_100.json")
                               .read_text(encoding="utf-8"))
        experiment = json.loads((ROOT / "data/leverage_experiment.json")
                                .read_text(encoding="utf-8"))
        wallet = json.loads((ROOT / "data/wallet_20.json")
                            .read_text(encoding="utf-8"))
        trades = normalize_trades(challenge, experiment, wallet)
        expected = (len(challenge["closed_trades"])
                    + len(wallet["closed_trades"])
                    + sum(len(s["closed_trades"])
                          for s in experiment["sleeves"].values()))
        self.assertEqual(len(trades), expected)
        learning = build_learning(challenge, experiment, wallet, CONFIG)
        self.assertEqual(learning["total"]["closed"], expected)
        self.assertIn("Seekha sabak:", learning["sabak_satar"])


if __name__ == "__main__":
    unittest.main()
