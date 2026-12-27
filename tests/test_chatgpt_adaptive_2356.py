"""ChatGPT 2026-12-24 23:56 diagnostic: SQD, capacity ranking,
friction components, universe audit, IDs — shadow sirf, qaida nahi."""
import unittest
from datetime import datetime, timezone

from paper_trade_bot.dream import (DreamScore, build_capacity_blocked_counterfactual,
                                   build_sqd_record, friction_components,
                                   rank_capacity_candidates, signal_ids,
                                   universe_audit)

NOW = datetime(2026, 12, 24, 23, 56, tzinfo=timezone.utc)
CONFIG = {"fees": {"buy_pct": 0.1, "sell_pct": 0.1, "slippage_pct": 0.05},
          "dream": {"min_score": 80, "friction_logger": {}}}


def score(symbol="XPLUSDT", total=90.0, friction=0.1, eligible=True):
    return DreamScore(symbol=symbol, kind="scout", tier="scout", price=1.0,
                      regime="trending", total=total, layers={}, layer_max={},
                      eligible=eligible, reasons=[], entry=1.0, stop=0.98,
                      target=1.03, risk_reward=1.5, profit_cost_multiple=10,
                      friction_r=friction,
                      friction_breakdown={"stop_distance_pct": 2.0,
                                          "spread_pct": None,
                                          "spread_note": "data nahi",
                                          "slippage_r": 0.05,
                                          "total_cost_pct": 0.3,
                                          "friction_r": friction,
                                          "max_friction_r": 0.2},
                      candle_open_time_ms=123456)


class TestChatGPT2356(unittest.TestCase):
    def test_ids_dedupe(self):
        ids = signal_ids(score(), "capacity_ranking")
        self.assertEqual(ids["signal_id"], "XPLUSDT:123456")
        self.assertEqual(ids["event_id"], "scan:123456")
        self.assertEqual(ids["shadow_label"], "SHADOW/EXPERIMENTAL")

    def test_capacity_rank_signal_time_only(self):
        ranks = rank_capacity_candidates(
            [score("GALAUSDT", 80.75, 0.09), score("XPLUSDT", 90.0, 0.2),
             score("AAAUSDT", 90.0, 0.05)])
        self.assertEqual(ranks, {"AAAUSDT": 1, "XPLUSDT": 2, "GALAUSDT": 3})

    def test_capacity_record_has_rank_and_components(self):
        rec = build_capacity_blocked_counterfactual(
            score(), CONFIG, NOW, "NEARUSDT", capacity_rank=1)
        self.assertEqual(rec["capacity_rank_signal_time"], 1)
        self.assertEqual(rec["experiment_id"], "capacity_ranking")
        self.assertIsNone(rec["friction_components"]["spread_pct"])
        self.assertIsNone(rec["friction_components"]["market_impact_pct"])

    def test_friction_components_split(self):
        c = friction_components(score().friction_breakdown, CONFIG)
        self.assertEqual(c["entry_fee_pct"], 0.1)
        self.assertEqual(c["exit_fee_r"], 0.05)
        self.assertEqual(c["max_friction_r"], 0.2)

    def test_universe_audit_denominators(self):
        info = {"universe_size": 160, "rejected": 36,
                "universe": [{"symbol": f"C{i}USDT"} for i in range(160)]}
        audit = universe_audit(info, ["C0USDT", "BTCUSDT"])
        self.assertEqual(audit["universe_scored_count"], 1)
        self.assertEqual(audit["not_deep_scored_count"], 159)
        self.assertEqual(audit["liquidity_rejected"], 36)

    def test_sqd_only_80_plus_immutable(self):
        self.assertIsNone(build_sqd_record(score(total=79.75), NOW))
        rec = build_sqd_record(score(), NOW)
        self.assertTrue(rec["immutable"])
        self.assertEqual(rec["original_score"], 90.0)
        self.assertEqual(rec["readings"], [])


if __name__ == "__main__":
    unittest.main()
