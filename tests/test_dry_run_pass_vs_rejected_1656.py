import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from paper_trade_bot.diagnostics import dry_run_pass_vs_rejected_signal_quality_audit_v1 as audit

def rec(eid, sym, decision, reason=None, bucket="timely", outcomes=None, costs=None):
    return {"event_id": eid, "symbol": sym, "decision": decision,
            "rejection_reason": reason, "regime": "trending",
            "evidence_bucket": bucket, "signal_ts_ms": 1000,
            "outcomes": outcomes or {},
            "costs": costs if costs is not None else
            {"fees_r": 0.1, "slippage_r": 0.05, "spread_r": 0.01, "funding_r": 0.0}}

def resolved(net):
    return {h: {"status": "RESOLVED", "fill_status": "FILLED",
                "net_r": net, "candle_start_ms": 2000}
            for h in ("1h", "4h", "24h")}

class T(unittest.TestCase):
    def test_groups_separate(self):
        r = audit([rec("a", "AEROUSDT", "DRY_RUN_PASS"),
                   rec("b", "ATOMUSDT", "REJECTED", "scout_volume"),
                   rec("c", "LITUSDT", "REJECTED", "stop_cap")])
        self.assertIn("all_gates_pass", r["groups"])
        self.assertIn("rejected:scout_volume", r["groups"])
        self.assertEqual(r["execution"], "NONE")
        self.assertEqual(r["ledger_mutations"], 0)
    def test_duplicate_event_once(self):
        r = audit([rec("a", "AEROUSDT", "DRY_RUN_PASS")] * 2)
        self.assertEqual(r["unique_events"], 1)
        self.assertEqual(r["duplicate_events"], 1)
    def test_no_fill_no_pnl(self):
        o = {"1h": {"status": "RESOLVED", "fill_status": "NO_FILL",
                    "net_r": 5.0, "candle_start_ms": 2000}}
        r = audit([rec("a", "AEROUSDT", "DRY_RUN_PASS", outcomes=o)])
        self.assertIsNone(r["records"][0]["outcomes"]["1h"]["net_r"])
        self.assertEqual(r["groups"]["all_gates_pass"]["horizons"]["1h"]["resolved"], 0)
    def test_future_candle_invalid(self):
        o = {"1h": {"status": "RESOLVED", "fill_status": "FILLED",
                    "net_r": 1.0, "candle_start_ms": 500}}
        r = audit([rec("a", "AEROUSDT", "DRY_RUN_PASS", outcomes=o)])
        self.assertEqual(r["records"][0]["outcomes"]["1h"]["status"],
                         "INVALID_FUTURE_CANDLE")
    def test_missing_cost_none_and_double_count_flag(self):
        r = audit([rec("a", "BNBUSDT", "REJECTED", "friction",
                       costs={"fees_r": 0.1, "double_counted": True})])
        self.assertIsNone(r["records"][0]["cost_total_r"])
        self.assertTrue(r["records"][0]["cost_double_counted"])
    def test_delayed_separate_from_timely_stats(self):
        r = audit([rec("a", "AEROUSDT", "DRY_RUN_PASS", bucket="delayed",
                       outcomes=resolved(2.0))])
        g = r["groups"]["all_gates_pass"]
        self.assertEqual(g["delayed_events"], 1)
        self.assertEqual(g["horizons"]["24h"]["resolved"], 0)
    def test_incomplete_is_insufficient_data(self):
        r = audit([rec("a", "AEROUSDT", "DRY_RUN_PASS", outcomes=resolved(1.0))])
        self.assertEqual(r["verdict"], "INSUFFICIENT_DATA")

if __name__ == "__main__":
    unittest.main()
