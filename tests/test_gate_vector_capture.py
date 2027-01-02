import math, tempfile, unittest
from pathlib import Path
from paper_trade_bot.gate_vector_capture import (
    GATES, build_event, build_report, record_event)
from paper_trade_bot.reset import candidate_diagnostics, _indicators

def cand(direction, failed):
    return {"direction": direction, "failed_gates": failed,
            "volume_ratio": 1.0, "rsi": 50.0}

IND = {"volume_ratio": 1.0, "ema20": 100, "ema50": 101,
       "ema200": 99, "atr": 1.0, "rsi": 50.0}

class T(unittest.TestCase):
    def test_volume_fail_baqi_gates_dikhte_hain(self):
        e = build_event(symbol="BTCUSDT", timeframe_minutes=15,
            candle_open_time_ms=1, indicator=IND,
            candidates=[cand("long", ["volume"]),
                        cand("short", ["volume", "trend", "rsi"])])
        self.assertEqual(e["directions"][0]["vector"]["volume"], "fail")
        self.assertEqual(e["directions"][0]["vector"]["trend"], "pass")
        self.assertEqual(e["directions"][0]["failed_count"], 1)
        self.assertEqual(e["directions"][1]["failed_count"], 3)

    def test_missing_nan_alag_pass_nahi(self):
        ind = {**IND, "rsi": math.nan, "volume_ratio": None}
        e = build_event(symbol="ETHUSDT", timeframe_minutes=30,
            candle_open_time_ms=2, indicator=ind,
            candidates=[cand("long", [])])
        v = e["directions"][0]["vector"]
        self.assertEqual(v["rsi"], "missing")
        self.assertEqual(v["volume"], "missing")
        self.assertEqual(e["directions"][0]["failed_count"], 0)

    def test_data_not_ready_sab_missing(self):
        e = build_event(symbol="SOLUSDT", timeframe_minutes=60,
            candle_open_time_ms=3, indicator=IND,
            candidates=[cand("long", ["data_not_ready"])])
        self.assertFalse(e["directions"][0]["data_ready"])
        self.assertTrue(all(v == "missing"
                            for v in e["directions"][0]["vector"].values()))

    def test_dedupe_aggregated_aur_chhupay_fail(self):
        with tempfile.TemporaryDirectory() as d:
            e = build_event(symbol="BTCUSDT", timeframe_minutes=15,
                candle_open_time_ms=1, indicator=IND,
                candidates=[cand("long", ["volume"]),
                            cand("short", ["volume", "trend"])])
            self.assertTrue(record_event(e, root=Path(d)))
            self.assertFalse(record_event(e, root=Path(d)))
            r = build_report(root=Path(d)); a = r["aggregated"]
            self.assertEqual(a["kul_check"], 1)
            self.assertEqual(a["direction_check"], 2)
            self.assertEqual(a["gates"]["volume"]["fail"], 2)
            self.assertEqual(a["gates"]["trend"]["pass"], 1)
            self.assertEqual(a["near_miss_sirf_1_fail"], 1)
            # kul fail 3, pehla fail 2, chhupa 1
            self.assertEqual(
                a["short_circuit_muqaabla"]["chhupay_fail"], 1)
            vf = a["volume_fail_subset"]
            self.assertEqual(vf["direction_check"], 2)
            self.assertEqual(vf["gates"]["trend"]["pass_pct_known"], 50.0)
            self.assertEqual(r["direction_wise"]["long"]["kul_check"], 1)
            self.assertEqual(r["timeframe_wise"]["15"]["kul_check"], 1)

    def test_candidate_diagnostics_se_asal_vector(self):
        candles = [{"open": 100, "high": 101, "low": 99, "close": 100,
                    "volume": 10, "open_time_ms": i * 900000}
                   for i in range(260)]
        inds = _indicators(candles)
        cands = candidate_diagnostics(candles, inds, 259, 15,
                                      entry_override=100.0)
        e = build_event(symbol="BTCUSDT", timeframe_minutes=15,
            candle_open_time_ms=candles[-1]["open_time_ms"],
            candidates=cands, indicator=inds[259])
        self.assertEqual(len(e["directions"]), 2)
        for d in e["directions"]:
            self.assertEqual(set(d["vector"]), set(GATES))
            self.assertEqual(d["vector"]["volume"], "fail")  # rvol 1 < 3

if __name__ == "__main__":
    unittest.main()
