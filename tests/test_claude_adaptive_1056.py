"""Claude 2026-12-25 10:56: scout control price_at_scan crash fix.

10:57 dream-scan KeyError: 'price_at_scan' par crash hua: scout
volume control record (HYPE 08:58) mein qeemat sirf raw_signal ke
andar thi, evaluate_counterfactual top-level maangta tha. Poora
scan save nahi hua. Fix: builder top-level price_at_scan likhta
hai, evaluator legacy record raw_signal se parhta hai, qeemat
bilkul na ho to data_gap nishan — crash kabhi nahi. Qaida koi
nahi badalta."""
import unittest
from datetime import datetime, timedelta, timezone

from paper_trade_bot.dream import evaluate_counterfactual

NOW = datetime(2026, 12, 25, 10, 57, tzinfo=timezone.utc)


class TestCounterfactualPriceAtScan(unittest.TestCase):
    def test_legacy_control_record_raw_signal_price(self):
        rec = {"symbol": "HYPEUSDT",
               "recorded_at": (NOW - timedelta(hours=2)).isoformat(),
               "raw_signal": {"price_at_scan": 70.46},
               "horizons": {"1": None, "4": None, "24": None},
               "status": "tracking"}
        out = evaluate_counterfactual(rec, 70.39, NOW)
        self.assertEqual(out["price_at_scan"], 70.46)
        self.assertEqual(out["horizons"]["1"]["move_pct"],
                         round((70.39 - 70.46) / 70.46 * 100, 3))
        self.assertIsNone(out["horizons"]["4"])
        self.assertEqual(out["status"], "tracking")

    def test_missing_price_marks_data_gap_not_crash(self):
        rec = {"symbol": "XUSDT",
               "recorded_at": (NOW - timedelta(hours=2)).isoformat(),
               "horizons": {"1": None}, "status": "tracking"}
        out = evaluate_counterfactual(rec, 1.0, NOW)
        self.assertTrue(out["data_gap"])
        self.assertIsNone(out["horizons"]["1"]["move_pct"])
        self.assertTrue(out["horizons"]["1"]["data_gap"])


if __name__ == "__main__":
    unittest.main()


from paper_trade_bot.dream import (mark_same_coin_resignal,
                                   safe_evaluate_counterfactual,
                                   validate_no_position_overlap)


class TestClaude1056Diagnostics(unittest.TestCase):
    def test_aero_hype_no_overlap_actual_timestamps(self):
        # AERO exit_at 03:58 UTC = 08:58 PKT; HYPE entry 08:58:27
        # PKT usi scan mein exit ke baad — overlap nahi.
        closed = [{"symbol": "AEROUSDT",
                   "exit_at": "2026-12-25T03:58:00+00:00"}]
        open_t = {"symbol": "HYPEUSDT",
                  "opened_at": "2026-12-25T08:58:27.869715+05:00"}
        out = validate_no_position_overlap(closed, open_t)
        self.assertFalse(out["overlap"])
        self.assertNotIn("invalid_backdated", open_t)

    def test_backdated_entry_flagged_not_deleted(self):
        closed = [{"symbol": "AEROUSDT",
                   "exit_at": "2026-12-25T09:00:00+05:00"}]
        open_t = {"symbol": "HYPEUSDT",
                  "entry_at": "2026-12-25T08:58:00+05:00"}
        out = validate_no_position_overlap(closed, open_t)
        self.assertTrue(out["overlap"])
        self.assertTrue(open_t["invalid_backdated"])
        self.assertEqual(out["detail"]["overlap_seconds"], 120.0)

    def test_quarantine_bad_record_scan_survives(self):
        quarantine = []
        bad = {"symbol": "XUSDT", "recorded_at": "not-a-date",
               "horizons": {"1": None}}
        out = safe_evaluate_counterfactual(bad, 1.0, NOW, quarantine)
        self.assertTrue(out["quarantined"])
        self.assertEqual(len(quarantine), 1)

    def test_same_coin_resignal_primary_once(self):
        log = []
        r1 = mark_same_coin_resignal(
            {"symbol": "HYPEUSDT"}, "HYPEUSDT", log)
        log.append(r1)
        r2 = mark_same_coin_resignal(
            {"symbol": "HYPEUSDT"}, "HYPEUSDT", log)
        self.assertTrue(r1["same_coin_resignal"])
        self.assertTrue(r1["overlaps_position"])
        self.assertTrue(r1["primary_resignal"])
        self.assertFalse(r2["primary_resignal"])
        r3 = mark_same_coin_resignal(
            {"symbol": "XLMUSDT"}, "HYPEUSDT", log)
        self.assertFalse(r3["same_coin_resignal"])
