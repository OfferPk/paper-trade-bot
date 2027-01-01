import copy
import unittest

from paper_trade_bot.diagnostics import (
    net_expectancy_and_cost_attribution_audit_v1 as audit)


def rec(event, ledger="challenge", gross=1.0, fees=0.1, slippage=0.05,
        **kw):
    base = {"ledger": ledger, "event_id": event, "symbol": "DEODUSDT",
            "status": "RESOLVED", "fill_status": "FILLED",
            "gross_r": gross, "fees_r": fees, "slippage_r": slippage,
            "candle_complete": True, "score": 88.4, "friction_r": 0.282,
            "volume_ratio": 1.013, "regime": "trending"}
    base.update(kw)
    return base


class NetExpectancyAuditTest(unittest.TestCase):
    def test_net_expectancy_and_ledger_separation(self):
        out = audit([rec("a"), rec("b", gross=-0.5),
                     rec("c", ledger="wallet", gross=2.0)])
        ch = out["ledgers"]["challenge"]
        self.assertEqual(ch["independent_resolved"], 2)
        self.assertAlmostEqual(ch["net_expectancy_r"], (0.85 - 0.65) / 2)
        self.assertAlmostEqual(ch["gross_expectancy_r"], 0.25)
        self.assertEqual(out["ledgers"]["wallet"]["independent_resolved"], 1)
        self.assertEqual(out["execution"], "NONE")
        self.assertEqual(out["ledger_mutations"], 0)

    def test_duplicate_and_overlap_counted_once(self):
        out = audit([rec("a", overlap_group="g1"),
                     rec("a", overlap_group="g1"),
                     rec("b", overlap_group="g1")])
        self.assertEqual(out["duplicates_skipped"], 2)
        self.assertEqual(
            out["ledgers"]["challenge"]["independent_resolved"], 1)

    def test_no_fill_counterfactual_pending_excluded(self):
        out = audit([
            rec("deod", status="COUNTERFACTUAL_ONLY",
                fill_status="COUNTERFACTUAL_ONLY", gross=None),
            rec("q", status="NO_FILL", fill_status="NO_FILL", gross=None),
            rec("p", status="PENDING", fill_status="PENDING", gross=None)])
        ch = out["ledgers"]["challenge"]
        self.assertEqual(ch["independent_resolved"], 0)
        self.assertEqual(ch["excluded_counterfactual_only"], 1)
        self.assertEqual(ch["excluded_no_fill"], 1)
        self.assertEqual(ch["excluded_pending"], 1)
        self.assertTrue(all(r["net_r"] is None for r in out["records"]))
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")

    def test_missing_cost_is_not_zero(self):
        out = audit([rec("a", fees=None)])
        row = out["records"][0]
        self.assertIn("fees_r_missing", row["issues"])
        self.assertIsNone(row["net_r"])
        self.assertEqual(
            out["ledgers"]["challenge"]["independent_resolved"], 0)
        self.assertEqual(
            out["ledgers"]["challenge"]["reconciliation_completeness_pct"],
            0.0)

    def test_funding_only_when_applicable(self):
        ok = audit([rec("a", funding_applicable=True, funding_r=0.02)])
        self.assertAlmostEqual(ok["records"][0]["net_r"], 0.83)
        missing = audit([rec("a", funding_applicable=True)])
        self.assertIn("funding_r_missing", missing["records"][0]["issues"])
        stray = audit([rec("a", funding_r=0.02)])
        self.assertIn("funding_provided_but_not_applicable",
                      stray["records"][0]["issues"])

    def test_net_mismatch_and_incomplete_candle_flagged(self):
        out = audit([rec("a", net_r=0.70),
                     rec("b", candle_complete=False)])
        self.assertIn("net_r_mismatch_double_count_suspect",
                      out["records"][0]["issues"])
        self.assertIn("incomplete_candle", out["records"][1]["issues"])
        self.assertEqual(
            out["ledgers"]["challenge"]["independent_resolved"], 0)

    def test_drawdown_streak_profit_factor_and_ci(self):
        rows = [rec("a", gross=1.15), rec("b", gross=-0.35),
                rec("c", gross=-0.35), rec("d", gross=0.65)]
        ch = audit(rows)["ledgers"]["challenge"]
        self.assertEqual((ch["wins"], ch["losses"]), (2, 2))
        self.assertAlmostEqual(ch["profit_factor_net"], 1.5 / 1.0)
        self.assertAlmostEqual(ch["max_drawdown_r"], 1.0)
        self.assertEqual(ch["longest_losing_streak"], 2)
        self.assertIsNotNone(ch["net_expectancy_ci95_r"])
        self.assertEqual(ch["verdict"], "INSUFFICIENT_DATA")
        self.assertEqual(
            ch["breakdowns"]["coin"]["DEODUSDT"]["verdict"],
            "INSUFFICIENT_DATA")

    def test_deterministic_and_no_mutation(self):
        rows = [rec("a"), rec("b", gross=-0.5)]
        snapshot = copy.deepcopy(rows)
        first, second = audit(rows), audit(rows)
        self.assertEqual(rows, snapshot)
        self.assertEqual(first["audit_hash"], second["audit_hash"])
        self.assertEqual(first["rule_change"], "NONE_EXECUTION_GATES")


if __name__ == "__main__":
    unittest.main()
