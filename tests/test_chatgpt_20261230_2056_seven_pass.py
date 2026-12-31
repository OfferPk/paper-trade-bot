import unittest
from paper_trade_bot.diagnostics import (
    seven_pass_counterfactual_integrity_audit_v1 as audit)

NOW = "2026-12-30T21:01:00+05:00"
SEVEN = [("NEARUSDT", 86.40), ("ZECUSDT", 86.40), ("DOSUSDT", 87.40),
         ("AEROUSDT", 90.15), ("UNIUSDT", 83.40), ("ENAUSDT", 85.95),
         ("TRUMPUSDT", 87.85)]
def rec(sym, score, **kw):
    base = {"event_id": f"e-{sym}", "signal_id": f"s-{sym}", "symbol": sym,
            "signal_time": "2026-12-30T20:57:00+05:00",
            "candle_complete": True, "score": score, "volume_ratio": 2.5,
            "gates": {"scout_volume": "PASS", "friction": "PASS"},
            "entry_fee_r": 0.03, "exit_fee_r": 0.03,
            "slippage_r": 0.03, "spread_r": 0.0,
            "live_ticker_ref": f"mexc:{sym}", "ledger_label": "challenge"}
    base.update(kw); return base
def seven():
    return [rec(s, sc) for s, sc in SEVEN]

class TestSevenPass(unittest.TestCase):
    def test_seven_pass_unexecuted_zero_mutation(self):
        out = audit(seven(), now=NOW)
        self.assertEqual(out["pass_count"], 7)
        self.assertEqual(out["execution_calls"], 0)
        self.assertEqual(out["ledger_mutations"], 0)
        for row in out["records"]:
            self.assertEqual(row["status"], "DRY_RUN_PASS_UNEXECUTED")
            self.assertIsNone(row["ledger_pnl"])
    def test_aero_selection_deterministic(self):
        self.assertEqual(audit(seven(), now=NOW)["selected_symbol"],
                         "AEROUSDT")
        self.assertEqual(
            audit(list(reversed(seven())), now=NOW)["selected_symbol"],
            "AEROUSDT")
    def test_eth_sol_friction_reject(self):
        for sym, score, fee in (("ETHUSDT", 97.00, 0.084),
                                ("SOLUSDT", 88.60, 0.085)):
            row = audit([rec(sym, score, entry_fee_r=fee, exit_fee_r=fee,
                             slippage_r=fee)], now=NOW)["records"][0]
            self.assertIn("friction", row["gate_fail"])
            self.assertEqual(row["status"], "REJECTED")
    def test_gen_data_insufficient_no_score(self):
        row = audit([rec("GENUSDT", 90.0, bars=32)],
                    now=NOW)["records"][0]
        self.assertEqual(row["status"], "DATA_INSUFFICIENT")
        self.assertIsNone(row["score"])
        self.assertIsNone(row["counterfactual_net_r"])
    def test_no_fill_data_gap_no_pnl(self):
        for fs in ("NO_FILL", "DATA_GAP"):
            row = audit([rec("AEROUSDT", 90.15, fill_status=fs,
                             counterfactual_gross_r=1.0, mfe_r=0.5,
                             mae_r=-0.2)], now=NOW)["records"][0]
            self.assertIsNone(row["counterfactual_net_r"])
            self.assertIsNone(row["outcome"])
            self.assertIsNone(row["mfe_r"])
            self.assertIsNone(row["mae_r"])
    def test_future_incomplete_duplicate(self):
        out = audit(seven() + [seven()[0],
                    rec("XUSDT", 90.0,
                        signal_time="2027-01-01T00:00:00+05:00"),
                    rec("YUSDT", 90.0, candle_complete=False)], now=NOW)
        self.assertEqual(out["duplicate_pnl"], 0)
        self.assertEqual(out["future_leakage"], 0)
    def test_horizons_and_ledger_separation(self):
        rows = audit([rec("AEROUSDT", 90.15, fill_status="VERIFIED_FILL",
                          counterfactual_gross_r=1.0, horizons={"1h": 0.2},
                          ledger_label="danger_shadow_delayed"),
                      rec("NEARUSDT", 86.40, ledger_label="challenge")],
                     now=NOW)["records"]
        self.assertEqual(rows[0]["horizon_status"]["1h"], "RESOLVED")
        self.assertEqual(rows[0]["horizon_status"]["4h"], "PENDING")
        self.assertEqual(rows[0]["ledger_label"],
                         "danger_shadow_delayed")
        self.assertEqual(rows[1]["ledger_label"], "challenge")
    def test_rule_change_none(self):
        out = audit(seven(), now=NOW)
        self.assertEqual(out["rule_change"], "NONE")
        self.assertEqual(out["execution"], "NONE")

if __name__ == "__main__":
    unittest.main()
