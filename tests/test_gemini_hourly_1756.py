import unittest

from paper_trade_bot.diagnostics import (
    resolved_counterfactual_scorecard, symbol_reentry_tags)


class TestGeminiHourly1756(unittest.TestCase):
    def test_reentry_tags_flag_recent_same_symbol(self):
        closed = [
            {"symbol": "AEROUSDT", "pnl": 0.05, "outcome": "win",
             "exit_at": "2026-12-25T10:00:00+05:00"},
            {"symbol": "AEROUSDT", "pnl": -0.0679, "outcome": "lose",
             "exit_at": "2026-12-25T17:00:00+05:00"},
            {"symbol": "BTCUSDT", "pnl": 1.0, "outcome": "win",
             "exit_at": "2026-12-25T17:30:00+05:00"},
        ]
        tags = symbol_reentry_tags(
            closed, "AEROUSDT", "2026-12-25T17:56:00+05:00",
            rsi_1h=75.46)
        self.assertEqual(tags["symbol_trades_24h"], 2)
        self.assertEqual(tags["last_symbol_outcome"], "lose")
        self.assertTrue(tags["would_block_symbol_cooldown_4h"])
        self.assertTrue(tags["would_block_overextended"])
        self.assertTrue(tags["diagnostic_only"])

    def test_reentry_tags_fresh_symbol(self):
        tags = symbol_reentry_tags(
            [], "CRVUSDT", "2026-12-25T17:56:00+05:00")
        self.assertEqual(tags["symbol_trades_24h"], 0)
        self.assertEqual(tags["last_symbol_outcome"], "none")
        self.assertFalse(tags["would_block_symbol_cooldown_4h"])
        self.assertFalse(tags["would_block_overextended"])

    def test_scorecard_excludes_data_gap(self):
        records = [
            {"status": "resolved", "outcome": "win", "net_r": 1.0},
            {"status": "resolved", "outcome": "lose", "net_r": -0.5},
            {"status": "data_gap"},
            {"status": "tracking"},
        ]
        card = resolved_counterfactual_scorecard(records)
        self.assertEqual(card["resolved"], 2)
        self.assertEqual((card["win"], card["lose"]), (1, 1))
        self.assertEqual(card["data_gap"], 1)
        self.assertEqual(card["avg_net_r"], 0.25)


if __name__ == "__main__":
    unittest.main()
