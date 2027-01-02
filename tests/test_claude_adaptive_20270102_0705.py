import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))
from paper_trade_bot.diagnostics import gate_counts_by_side, near_miss_short_record

def test_gate_counts_split_by_side():
    rows = [
        {"side": "long", "failed_gates": ["trend_ema50_200"]},
        {"side": "long", "failed_gates": ["volume>=3"]},
        {"side": "short", "failed_gates": ["volume>=3"]},
        {"side": "short", "failed_gates": []},
    ]
    out = gate_counts_by_side(rows)
    assert out["long"]["checked"] == 2 and out["long"]["passed"] == 0
    assert out["short"]["checked"] == 2 and out["short"]["passed"] == 1
    assert out["short"]["blocked_by_gate"] == {"volume>=3": 1}

def test_near_miss_single_gate_falling():
    r = near_miss_short_record(symbol="SOLUSDT", failed_gates=["volume>=3"],
                               btc_24h_pct=-3.5, entry_price=100.0)
    assert r["is_near_miss"] and r["blocking_gate"] == "volume>=3"
    assert r["market_regime"] == "falling"
    assert r["counts_toward_account"] is False

def test_multi_gate_not_near_miss_and_normal_regime():
    r = near_miss_short_record(symbol="ETHUSDT",
                               failed_gates=["volume>=3", "ema20_reclaim"],
                               btc_24h_pct=-1.0)
    assert not r["is_near_miss"] and r["blocking_gate"] is None
    assert r["market_regime"] == "normal"
    assert r["decision_min_resolved_episodes"] == 100
