import unittest
from datetime import datetime
from paper_trade_bot.reset import PKT
from paper_trade_bot.sympathy import (find_candidates, line, new_ledger,
                                      open_trade, record_scan,
                                      verify_candidate)


def candles(symbol, closes):
    return [{"symbol": symbol, "open_time_ms": i * 900000,
             "open": c, "high": c * 1.001, "low": c * 0.999,
             "close": c, "volume": 100.0} for i, c in enumerate(closes)]


class SympathyTest(unittest.TestCase):
    def setUp(self):
        base = [100 + (i % 5) * 0.1 for i in range(80)]
        leader = base[:-4] + [101, 102, 103, 104]
        lagging = [x * 0.5 for x in base]
        exhausted = base[:-4] + [101, 102, 103, 104]
        self.data = {"LEADUSDT": candles("LEADUSDT", leader),
                     "LAGUSDT": candles("LAGUSDT", lagging),
                     "DONEUSDT": candles("DONEUSDT", exhausted)}

    def test_finder_leader_excluded_lagging_related(self):
        found = find_candidates(self.data, 15, {})
        symbols = [c["symbol"] for c in found["candidates"]]
        self.assertIn("LAGUSDT", symbols)
        self.assertNotIn("LEADUSDT", symbols)
        self.assertNotIn("DONEUSDT", symbols)
        self.assertIn("DONEUSDT", found["exhausted_excluded"])
        cand = found["candidates"][0]
        self.assertGreaterEqual(cand["correlation"], 0.6)
        self.assertEqual(cand["decision_price"],
                         self.data["LAGUSDT"][-1]["close"])

    def test_verifier_separate_rejects_without_existing_gates(self):
        found = find_candidates(self.data, 15, {})
        cand = found["candidates"][0]
        verdict = verify_candidate(cand, self.data["LAGUSDT"], [], {}, live_price={"price": 50.0, "source": "test:live", "fetched_at_pkt": "2026-12-29T10:26:00+05:00"})
        self.assertFalse(verdict["approved"])
        self.assertTrue(any("gates" in r for r in verdict["reasons"]))

    def test_weak_evidence_no_trade(self):
        cand = {"symbol": "LAGUSDT", "leader": "LEADUSDT",
                "direction": "long", "timeframe_minutes": 15,
                "evidence": ["leader_move"]}
        verdict = verify_candidate(cand, self.data["LAGUSDT"], [], {})
        self.assertFalse(verdict["approved"])

    def test_record_and_open_counts_exact(self):
        found = find_candidates(self.data, 15, {})
        cand = found["candidates"][0]
        ledger = new_ledger()
        decisions = [{"candidate": c, "approved": False,
                      "reasons": ["gates"]} for c in found["candidates"]]
        record_scan(ledger, found, decisions, 15,
                    now=datetime(2026, 12, 28, tzinfo=PKT))
        self.assertIn("candidate 2 approved 0 rejected 2",
                      line(ledger))
        signal = {"direction": "long", "entry": 50.0, "stop": 49.0,
                  "target": 52.0}
        trade = open_trade(ledger, cand, signal,
                           now=datetime(2026, 12, 28, tzinfo=PKT))
        self.assertEqual(trade["entry"], 50.0)
        self.assertIsNone(open_trade(ledger, cand, signal))


if __name__ == "__main__":
    unittest.main()
