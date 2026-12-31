import copy, sys, unittest
sys.path.insert(0, "src")
from paper_trade_bot.multi_gate_rejection_counterfactual import (
    multi_gate_rejection_counterfactual_reconciliation_v2 as v2)

def rec(sid, eid, sym, score, reasons, **kw):
    r = {"signal_id": sid, "event_id": eid, "symbol": sym, "direction": "long",
         "signal_timestamp": "2026-12-31T22:58:00+05:00", "raw_score": score,
         "effective_score": score, "volume_ratio": 1.48, "friction_r": 0.1,
         "macro_status": "FAIL", "all_rejection_reasons": reasons,
         "regime": "trending", "gate_config_hash": "h"}
    r.update(kw); return r

class V2(unittest.TestCase):
    def test_hype_macro_only_take_multiple_one_event(self):
        out = v2([rec("a","e1","HYPEUSDT",83.20,["macro"]),
                  rec("b","e2","TAKEUSDT",80.20,["macro","scout_volume","stop_cap"])])
        self.assertEqual(out["groups"]["MACRO_ONLY"]["candidates"], 1)
        g = out["groups"]["MULTIPLE_GATE_OVERLAP"]
        self.assertEqual((g["candidates"], g["independent_events"]), (1,1))
        self.assertEqual(g["labels_preserved"], ["MACRO","SCOUT_VOLUME","STOP_CAP"])
        self.assertEqual(g["verdict"], "INSUFFICIENT_DATA")
    def test_duplicate_signal_and_shared_event_count_once(self):
        r = rec("a","e1","HYPEUSDT",83.2,["macro"])
        out = v2([r, dict(r), rec("b","e1","HYPEUSDT",83.2,["macro"])])
        self.assertEqual(out["duplicate_observations"], 1)
        self.assertEqual(out["independent_events"], 1)
    def test_no_fill_and_missing_cost_no_pnl(self):
        hr = {"1H": {"status":"RESOLVED","fill_status":"NO_FILL","net_r":5.0},
              "4H": {"status":"RESOLVED","fill_status":"FILLED","gross_r":1.0}}
        out = v2([rec("a","e1","HYPEUSDT",83.2,["macro"],horizon_results=hr)])
        h = out["groups"]["MACRO_ONLY"]["horizons"]
        self.assertIsNone(h["1H"]["net_expectancy_r"]); self.assertEqual(h["1H"]["no_fill"],1)
        self.assertIsNone(h["4H"]["net_expectancy_r"])
    def test_below_80_excluded_input_immutable(self):
        rows=[rec("a","e1","X",79.9,["macro"])]; before=copy.deepcopy(rows)
        out=v2(rows); self.assertEqual(out["labelled_candidates"],0); self.assertEqual(rows,before)
        self.assertTrue(out["diagnostic_only"]); self.assertFalse(out["blocks_entry"])
    def test_net_r_after_costs(self):
        hr={"1H":{"status":"RESOLVED","fill_status":"FILLED","gross_r":2.0,"cost_r":0.5}}
        out=v2([rec("a","e1","HYPEUSDT",83.2,["macro"],horizon_results=hr)])
        self.assertEqual(out["groups"]["MACRO_ONLY"]["horizons"]["1H"]["net_expectancy_r"],1.5)
if __name__=="__main__": unittest.main()
