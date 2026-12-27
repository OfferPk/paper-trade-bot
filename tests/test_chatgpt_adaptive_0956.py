"""ChatGPT 2026-12-25 09:56 diagnostic: resolver reconciliation.
Koi gate/risk qaida nahi badalta."""
import unittest
from datetime import datetime, timedelta, timezone

from paper_trade_bot.dream import (
    build_counterfactual_resolution_record,
    counterfactual_status_reconciliation, scout_cohort_stage,
    validate_resolver_candles)

NOW = datetime(2026, 12, 25, 9, 56, tzinfo=timezone.utc)
REC = {"symbol": "XLMUSDT", "recorded_at": NOW.isoformat(),
       "signal_id": "sig1", "event_id": "ev1", "price_at_scan": 0.1199,
       "entry": 0.1199, "stop": 0.1180, "target": 0.1228,
       "status": "tracking"}


def candle(minutes, **kw):
    base = {"open_time": NOW + timedelta(minutes=minutes),
            "open": 100.0, "high": 101.0, "low": 99.0, "close": 100.5,
            "complete": True}
    base.update(kw)
    return base


class ChatGpt0956Tests(unittest.TestCase):
    def test_reconciliation_silent_missing_nahi(self):
        rejected = [REC, {**REC, "signal_id": "s2", "event_id": "ev2",
                          "status": "resolved"},
                    {**REC, "signal_id": "s3", "event_id": "ev3",
                     "data_gap": "candle nahi"}]
        pullback = ([{"status": "filled"}] * 20
                    + [{"status": "no_fill"}] * 12
                    + [{"status": "tracking"}])
        out = counterfactual_status_reconciliation(
            rejected, pullback, [{**REC, "status": "tracking"}])
        self.assertEqual(out["rejected_counterfactual"]["total"], 3)
        self.assertEqual(out["rejected_counterfactual"]
                         ["by_status"]["PENDING"], 1)
        self.assertEqual(out["rejected_counterfactual"]
                         ["by_status"]["DATA_GAP"], 1)
        self.assertEqual(out["rejected_counterfactual"]
                         ["silent_missing"], 0)
        # 33-20-12=1 explicit other, silent missing nahi
        self.assertEqual(out["pullback"]["other_explicit"], 1)
        self.assertFalse(out["capacity_outcome_in_actual_pnl"])
        self.assertFalse(out["gate_change_allowed"])

    def test_cohort_stages(self):
        self.assertEqual(scout_cohort_stage(0)["stage"],
                         "INSUFFICIENT_DATA")
        self.assertEqual(scout_cohort_stage(25)["stage"],
                         "data_quality_only_20_29")
        self.assertEqual(scout_cohort_stage(40)["stage"],
                         "exploratory_30_49")
        self.assertEqual(scout_cohort_stage(50)["stage"],
                         "initial_comparison_50")
        self.assertEqual(scout_cohort_stage(100)["stage"],
                         "stronger_validation_100")
        self.assertFalse(scout_cohort_stage(100)["gate_review_allowed"])

    def test_resolution_record_frozen_horizons(self):
        for horizon in (1, 4, 24):
            rec = build_counterfactual_resolution_record(REC, horizon)
            self.assertEqual(rec["event_id"], "ev1")
            self.assertEqual(rec["status"], "PENDING")
            self.assertFalse(rec["candle_touch_is_fill"])
            self.assertIsNone(rec["mfe_r_v2"])  # fill ke baghair nahi
            self.assertFalse(rec["actual_account_pnl"])
        due = build_counterfactual_resolution_record(REC, 4)
        self.assertEqual(due["resolution_due_ts"],
                         (NOW + timedelta(hours=4)).isoformat())

    def test_validate_candles(self):
        ok = validate_resolver_candles(
            REC, [candle(-60), candle(0), candle(60),
                  candle(120, complete=False)], 4)
        self.assertEqual(ok["status"], "PENDING")
        self.assertEqual(ok["usable"], 2)
        self.assertEqual(ok["ignored"], 2)
        gap = validate_resolver_candles(REC, [candle(0), candle(120)], 4)
        self.assertEqual(gap["status"], "DATA_GAP")
        self.assertFalse(gap["publish_result"])
        bad = validate_resolver_candles(
            REC, [candle(0, high=99.5, close=100.5)], 4)
        self.assertEqual(bad["status"], "INVALID")
        empty = validate_resolver_candles(REC, [], 4)
        self.assertEqual(empty["status"], "DATA_GAP")


if __name__ == "__main__":
    unittest.main()
