import unittest

from paper_trade_bot.wallet_loss_audit import gate_attribution, wallet_loss_audit


def trade(pnl, momentum=0.5):
    return {"symbol": "XUSDT", "direction": "long", "entry": 1.0, "exit": 1.01,
            "pnl": pnl, "notional": 1000.0, "outcome": "win" if pnl > 0 else "lose",
            "signal": {"momentum_5m_pct": momentum},
            "costs": {"entry_fee": 0.5, "exit_fee": 0.5, "slippage_cost": 0.4,
                      "funding_cost": 0.0, "total_cost": 1.4}}


class WalletLossAuditTest(unittest.TestCase):
    def test_reconciliation_and_components(self):
        a = wallet_loss_audit(200.0, 200.0 + 2.0 - 3.0, [trade(2.0), trade(-3.0)])
        self.assertTrue(a["reconciled"])
        self.assertTrue(a["gross_minus_costs_equals_net"])
        self.assertEqual(a["total_costs"], 2.8)
        self.assertIsNone(a["cost_components"]["spread_cost"])  # double-count nahi
        self.assertEqual(a["rows"][0]["cost_over_notional"], 0.0014)

    def test_late_entry_flag(self):
        a = wallet_loss_audit(200.0, 199.0, [trade(-1.0, momentum=0.9), trade(0.0)])
        self.assertEqual(a["late_entry_count"], 1)
        self.assertEqual(a["late_entry_expectancy"], -1.0)

    def test_gate_attribution_primary_and_all(self):
        g = gate_attribution([{"symbol": "TIAUSDT", "score": 84.85,
                               "rejection_reasons": ["scout_volume", "friction"]}])
        self.assertEqual(g["gate_pass_count"], 0)
        self.assertEqual(g["candidates"][0]["primary_rejection"], "scout_volume")
        self.assertFalse(g["candidates"][0]["hypothetical_fill_is_actual"])
        self.assertEqual(g["candidates"][0]["counterfactual_24h"], "PENDING")


if __name__ == "__main__":
    unittest.main()
