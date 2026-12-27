import unittest
from paper_trade_bot.passed_signal_counterfactual_audit import (
    passed_signal_counterfactual_audit, cost_reconciliation,
    out_of_sample_report)

DOS = {"signal_id": "dos-20261227-0658", "symbol": "DOSUSDT",
       "direction": "long", "timestamp": "2026-12-27T01:58:00+00:00",
       "score": 82.0, "friction_r": 0.1, "volume_ratio": 2.5,
       "gate_config_version": "g1", "cost_model_version": "c1",
       "spread_r": 0.01, "slippage_r": 0.02, "fee_r": 0.03,
       "funding_r": 0.0}


class DosAuditTest(unittest.TestCase):
    def test_dos_pending_counterfactual_only(self):
        out = passed_signal_counterfactual_audit([DOS, dict(DOS)])
        self.assertEqual(out["record_count"], 1)  # duplicate nahi
        rec = out["records"][0]
        self.assertEqual(rec["symbol"], "DOSUSDT")
        self.assertFalse(rec["execution_performed"])
        self.assertEqual(rec["counterfactual_status"], "PENDING")
        self.assertEqual(rec["horizons"],
                         {"1h": "PENDING", "4h": "PENDING", "24h": "PENDING"})
        self.assertFalse(out["ledger_touched"])

    def test_cost_reconciliation_missing_is_data_gap_not_zero(self):
        recs = passed_signal_counterfactual_audit([DOS])["records"]
        ok = cost_reconciliation(recs)
        self.assertEqual(ok["rows"][0]["status"], "RECONCILED")
        self.assertAlmostEqual(ok["rows"][0]["total_cost_r"], 0.06)
        gap = dict(DOS, signal_id="x", spread_r=None)
        recs2 = passed_signal_counterfactual_audit([gap])["records"]
        bad = cost_reconciliation(recs2)
        self.assertEqual(bad["rows"][0]["status"], "DATA_GAP")
        self.assertIsNone(bad["rows"][0]["total_cost_r"])
        self.assertFalse(bad["missing_cost_assumed_zero"])

    def test_out_of_sample_insufficient_and_metrics(self):
        recs = passed_signal_counterfactual_audit([DOS])["records"]
        rep = out_of_sample_report(recs)
        self.assertEqual(rep["verdict"], "INSUFFICIENT_DATA")
        self.assertEqual(rep["resolved_independent_events"], 0)
        fake = [{"event_id": "e%d" % i, "horizons": {"24h": "RESOLVED"},
                 "net_r": {"24h": 1.0 if i % 2 else -0.5}}
                for i in range(30)]
        fake.append({"event_id": "e0", "horizons": {"24h": "RESOLVED"},
                     "net_r": {"24h": 99.0}})  # same event, ek baar
        fake.append({"event_id": "nf", "horizons": {"24h": "NO_FILL"},
                     "net_r": {"24h": None}})
        rep2 = out_of_sample_report(fake)
        self.assertEqual(rep2["resolved_independent_events"], 30)
        self.assertEqual(rep2["no_fill_count"], 1)
        self.assertAlmostEqual(rep2["net_expectancy_r"], 0.25)
        self.assertAlmostEqual(rep2["profit_factor"], 2.0)


if __name__ == "__main__":
    unittest.main()
