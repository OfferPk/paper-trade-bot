import unittest

from paper_trade_bot.diagnostics import (same_coin_resignal,
                                         sleeve_outcome_invariant)


class TestSleeveOutcomeInvariant(unittest.TestCase):
    def test_dos_1156_missing_reasons_flagged(self):
        entry = {"symbol": "DOSUSDT", "passed": True,
                 "opened_sleeves": [],
                 "skipped_reasons": ["100x: stop liquidation ke paar"]}
        out = sleeve_outcome_invariant(entry)
        self.assertFalse(out["ok"])
        missing = {v["sleeve"] for v in out["violations"]}
        self.assertEqual(missing, {"50x", "wallet"})

    def test_complete_outcomes_ok(self):
        entry = {"opened_sleeves": ["50x"],
                 "skipped_reasons": ["100x: stop liquidation ke paar",
                                     "wallet: half_size skip"]}
        self.assertTrue(sleeve_outcome_invariant(entry)["ok"])

    def test_opened_and_skipped_is_violation(self):
        entry = {"opened_sleeves": ["50x"],
                 "skipped_reasons": ["50x: symbol_position_open",
                                     "100x: x", "wallet: y"]}
        out = sleeve_outcome_invariant(entry)
        self.assertFalse(out["ok"])
        self.assertEqual(out["violations"][0]["violation"],
                         "opened_and_skipped")


class TestSameCoinResignal(unittest.TestCase):
    def test_dos_distinct_candles_is_resignal_not_dedupe(self):
        prev = {"symbol": "DOSUSDT", "candle_open_time_ms": 1798353660000}
        cur = {"symbol": "DOSUSDT", "candle_open_time_ms": 1798354500000}
        out = same_coin_resignal(prev, cur, open_symbol="DOSUSDT")
        self.assertTrue(out["same_coin_resignal"])
        self.assertFalse(out["dedupe_bug"])
        self.assertFalse(out["counts_as_primary"])
        self.assertTrue(out["position_already_open"])
        self.assertFalse(out["blocks_entry"])

    def test_same_candle_is_dedupe_bug(self):
        prev = {"symbol": "DOSUSDT", "candle_open_time_ms": 123}
        cur = {"symbol": "DOSUSDT", "candle_open_time_ms": 123}
        out = same_coin_resignal(prev, cur)
        self.assertTrue(out["dedupe_bug"])
        self.assertFalse(out["same_coin_resignal"])

    def test_different_symbol_is_primary(self):
        out = same_coin_resignal({"symbol": "DOSUSDT"},
                                 {"symbol": "ORCAUSDT"})
        self.assertTrue(out["counts_as_primary"])


if __name__ == "__main__":
    unittest.main()
