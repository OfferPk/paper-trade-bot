import copy, unittest
from src.paper_trade_bot.diagnostics import (
    two_pass_candidate_counterfactual_lifecycle_audit_v1 as audit)

GATES = {"score_80plus": True, "friction": True, "scout_volume": True,
         "macro": True, "choppy": True, "anti_chase": True}

def cand(sym, note=False, horizons=None):
    return {"signal_id": f"s-{sym}", "event_id": f"e-{sym}", "symbol": sym,
            "score": 85.0, "config_version": "v1", "gates": dict(GATES),
            "hypothetical_execute_note": note,
            "counterfactual_entry": 1.0, "horizons": horizons or {}}

class TestTwoPassLifecycleAudit(unittest.TestCase):
    def test_two_pass_reconciled_no_fill(self):
        r = audit([cand("GRVTUSDT", note=True), cand("ADAUSDT")])
        assert r["verdict"] == "RECONCILED" and r["pass_count"] == 2
        assert r["actual_paper_fills"] == 0 and r["ledger_mutations"] == 0
        assert all(x["execution_status"] == "NOT_EXECUTED" for x in r["records"])
        assert all(x["paper_fill"] == "NO_FILL" and x["actual_pnl"] == 0
                   for x in r["records"])

    def test_execute_note_separate_from_execution(self):
        r = audit([cand("GRVTUSDT", note=True), cand("ADAUSDT")])
        grvt = r["records"][0]
        assert grvt["hypothetical_execute_note"] is True
        assert grvt["execution_status"] == "NOT_EXECUTED"

    def test_incomplete_horizons_pending_no_outcome(self):
        r = audit([cand("GRVTUSDT"), cand("ADAUSDT")])
        for rec in r["records"]:
            for h in ("1H", "4H", "24H"):
                assert rec["horizons"][h]["status"] == "PENDING"
                assert rec["horizons"][h]["hypothetical_net_r"] is None
                assert rec["horizons"][h]["outcome"] is None

    def test_duplicate_signal_counted_once(self):
        r = audit([cand("GRVTUSDT"), cand("GRVTUSDT"), cand("ADAUSDT")])
        assert r["pass_count"] == 2 and r["duplicates_skipped"] == 1

    def test_missing_cost_net_none_not_zero(self):
        h = {"1H": {"complete": True, "hypothetical_gross_r": 0.5,
                    "costs": {"fee_r": 0.1}}}
        r = audit([cand("GRVTUSDT", horizons=h), cand("ADAUSDT")])
        assert r["records"][0]["horizons"]["1H"]["hypothetical_net_r"] is None
        assert r["records"][0]["horizons"]["1H"]["status"] == "PENDING"

    def test_resolved_net_after_costs_once(self):
        h = {"4H": {"complete": True, "hypothetical_gross_r": 1.0,
                    "costs": {"fee_r": 0.1, "slippage_r": 0.05}}}
        r = audit([cand("GRVTUSDT", horizons=h), cand("ADAUSDT")])
        rec = r["records"][0]["horizons"]["4H"]
        assert rec["status"] == "RESOLVED"
        assert abs(rec["hypothetical_net_r"] - 0.85) < 1e-9
        assert rec["outcome"] == "win"

    def test_gate_trace_failure_mismatch(self):
        bad = cand("ADAUSDT"); bad["gates"]["scout_volume"] = False
        r = audit([cand("GRVTUSDT"), bad])
        assert r["verdict"] == "UNEXPLAINED_MISMATCH"

    def test_deterministic_and_input_unchanged(self):
        inp = [cand("GRVTUSDT", note=True), cand("ADAUSDT")]
        before = copy.deepcopy(inp)
        r1, r2 = audit(inp), audit(inp)
        assert r1["audit_hash"] == r2["audit_hash"]
        assert inp == before
