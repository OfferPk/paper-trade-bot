import sys, os, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from paper_trade_bot.diagnostics import shadow_cap_and_gate_consistency_audit as audit

def cand(**kw):
    d = {"signal_id": "s1", "raw_score": 90.0, "effective_score": 75.0,
         "shadow_cap_applied": True, "cap_config_version": "v1",
         "score_components": {"trend": 20}, "gate_config_hash": "h1"}
    d.update(kw); return d

def test_reconcile():
    r = audit([cand(), cand(signal_id="s2", effective_score=85.0, shadow_cap_applied=False)], "h1")
    assert r["raw_80plus"] == 2 and r["effective_80plus"] == 1 and r["shadow_capped"] == 1 and r["reconciles"]

def test_missing_component_not_zero():
    r = audit([cand(score_components={"trend": None})], "h1")
    assert any(i["issue"] == "DATA_GAP_COMPONENT" for i in r["issues"])

def test_config_mismatch():
    r = audit([cand(gate_config_hash="h2")], "h1")
    assert any(i["issue"] == "CONFIG_MISMATCH" for i in r["issues"])

def test_non_deterministic():
    r = audit([cand(), cand(effective_score=70.0)], "h1")
    assert any(i["issue"] == "NON_DETERMINISTIC_CAP" for i in r["issues"])

def test_capped_counted_as_pass():
    r = audit([cand(effective_score=82.0, counted_as_effective_pass=True)], "h1")
    assert any(i["issue"] == "CAPPED_COUNTED_AS_PASS" for i in r["issues"])

def test_raw_preserved():
    c = cand(); audit([c], "h1"); assert c["raw_score"] == 90.0

def test_diagnostic_only():
    r = audit([cand()], "h1"); assert r["diagnostic_only"] and not r["blocks_entry"]

class T(unittest.TestCase):
    def test_reconcile(self): test_reconcile()
    def test_missing_component_not_zero(self): test_missing_component_not_zero()
    def test_config_mismatch(self): test_config_mismatch()
    def test_non_deterministic(self): test_non_deterministic()
    def test_capped_counted_as_pass(self): test_capped_counted_as_pass()
    def test_raw_preserved(self): test_raw_preserved()
    def test_diagnostic_only(self): test_diagnostic_only()
