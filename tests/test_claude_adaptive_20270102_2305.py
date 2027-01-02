"""Claude CFO 2027-01-02 23:05: ledger ginti milaana."""
import unittest

from paper_trade_bot import diagnostics as dg

DANGER = {
    "closed_trades": [
        {"symbol": "AEROUSDT", "outcome": "win", "pnl": 4.576311,
         "opened_at_pkt": "2026-12-29T15:57:15+05:00", "entry": 0.3794},
        {"symbol": "CRVUSDT", "outcome": "win", "pnl": 1.908144,
         "opened_at_pkt": "2026-12-31T01:02:40+05:00", "entry": 0.1314},
        {"symbol": "XRPUSDT", "outcome": "lose", "pnl": -1.529967,
         "opened_at_pkt": "2026-12-31T21:01:08+05:00", "entry": 1.0},
        {"symbol": "XRPUSDT", "outcome": "win", "pnl": 4.725264,
         "opened_at_pkt": "2027-01-02T19:01:17+05:00", "entry": 0.7202},
    ],
    "open_trade": {"symbol": "BTCUSDT",
                   "opened_at_pkt": "2027-01-02T21:01:17+05:00",
                   "entry": 46959.41},
}
COHORT60 = {"closed_trades": [],
            "open_trade": {"symbol": "HYPEUSDT",
                           "opened_at": "2027-01-02T21:01:17+05:00",
                           "entry": 69.38}}


class Claude2305Tests(unittest.TestCase):
    def test_band_win_lose_balance(self):
        r = dg.ledger_reconciliation(
            {"danger": DANGER, "cohort60": COHORT60},
            reported_balance=1005.103441)
        self.assertEqual((r["band_kul"], r["win_kul"], r["lose_kul"]),
                         (4, 3, 1))
        self.assertEqual(r["khuli_kul"], 2)
        self.assertTrue(r["band_barabar_win_lose_be"])
        self.assertAlmostEqual(r["expected_balance"], 1009.679752,
                               places=6)
        # Reported balance AERO win (4.576311) shamil nahi karta.
        self.assertAlmostEqual(r["balance_farq"], -4.576311, places=6)
        self.assertEqual(r["duplicate_trade_ids"], [])

    def test_duplicate_trade_id_flag(self):
        dup = {"closed_trades": [dict(DANGER["closed_trades"][0])],
               "open_trade": None}
        r = dg.ledger_reconciliation({"a": DANGER, "b": dup})
        self.assertEqual(len(r["duplicate_trade_ids"]), 1)

    def test_breakeven_ginti(self):
        led = {"closed_trades": [{"symbol": "X", "outcome": "flat",
                                  "pnl": 0.0, "entry": 1,
                                  "opened_at_pkt": "t"}],
               "open_trade": None}
        r = dg.ledger_reconciliation({"x": led})
        self.assertEqual(r["breakeven_ya_anya_kul"], 1)
        self.assertTrue(r["band_barabar_win_lose_be"])


if __name__ == "__main__":
    unittest.main()
