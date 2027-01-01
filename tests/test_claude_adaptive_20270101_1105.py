"""Claude CFO mukhtasar mashwara 2027-01-01 11:06 PKT.

QAIDON KE ANDAR: aagay ka waqt-par shadow record freeze code par,
sirf signal_age_seconds<=120 + live fill ginti mein, gross/fee/
slippage/funding/net R alag, 100 trades par sirf data/kharch sehat.
Chief naya hadaf 10:26: kharch baad musbat expectancy, ginti hadaf
nahi. QAIDA-TABDEELI NONE, gate/size nahi badla, XRP mechanical.
"""
import unittest

from paper_trade_bot.diagnostics import (
    forward_shadow_preregistration, forward_shadow_record,
    forward_shadow_summary)

BASE = {"symbol": "XRPUSDT", "skill": "falling_market_short",
        "entry": 100.0, "stop": 101.0, "margin": 20.0, "leverage": 5.0,
        "entry_price_basis": "live_ticker", "gross_pnl": 1.2,
        "fee": 0.1, "slippage": 0.05, "funding": 0.01, "pnl": 1.04}


class T(unittest.TestCase):
    def test_preregistration_frozen_terms(self):
        pre = forward_shadow_preregistration(
            {"danger_skills.py": "9722fd53"}, "2027-01-01T11:05:00+05:00")
        self.assertTrue(pre["frozen_code"])
        self.assertEqual(pre["review_at"], 100)
        self.assertEqual(pre["rule_change"], "NONE")

    def test_on_time_live_counted_costs_separate(self):
        rec = forward_shadow_record({**BASE, "signal_age_seconds": 60})
        self.assertTrue(rec["counted"])
        # risk = 20*5*1/100 = 1.0, is liye R = raqam
        self.assertEqual(rec["gross_r"], 1.2)
        self.assertEqual(rec["fee_r"], 0.1)
        self.assertEqual(rec["net_r"], 1.04)

    def test_delayed_and_unverified_excluded(self):
        late = forward_shadow_record({**BASE, "signal_age_seconds": 3679})
        self.assertFalse(late["counted"])
        self.assertEqual(late["excluded_reason"], "delayed_over_120s")
        unknown = forward_shadow_record(BASE)
        self.assertEqual(unknown["excluded_reason"], "age_unverified")

    def test_missing_cost_split_not_invented(self):
        trade = {k: v for k, v in BASE.items()
                 if k not in ("fee", "slippage", "funding")}
        rec = forward_shadow_record({**trade, "signal_age_seconds": 30})
        self.assertIsNone(rec["fee_r"])
        self.assertIsNone(rec["funding_r"])

    def test_summary_no_edge_claim_before_100(self):
        recs = [forward_shadow_record({**BASE, "signal_age_seconds": 60}),
                forward_shadow_record({**BASE, "signal_age_seconds": 999,
                                       "pnl": -5.0})]
        out = forward_shadow_summary(recs)
        self.assertEqual(out["counted_closed"], 1)
        self.assertEqual(out["avg_net_r_after_costs"], 1.04)
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")


if __name__ == "__main__":
    unittest.main()
