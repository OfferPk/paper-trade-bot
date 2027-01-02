import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))
from paper_trade_bot.diagnostics import volume_ratio_base_rate

def candles(vols):
    return [{"ts": i, "volume": v} for i, v in enumerate(vols)]

def test_all_below():
    data = {s: candles([100.0]*30) for s in ("A", "B")}
    r = volume_ratio_base_rate(data)
    assert r["pct_at_or_above_threshold"] == 0.0
    assert r["pct_scans_all_below_threshold"] == 100.0
    assert r["rule_change"] == "NONE" and r["gate_relaxation_evidence"] is False

def test_spike_above():
    data = {"A": candles([100.0]*20 + [400.0]), "B": candles([100.0]*21)}
    r = volume_ratio_base_rate(data)
    assert r["candles_checked"] == 2
    assert r["pct_at_or_above_threshold"] == 50.0
    assert r["pct_scans_all_below_threshold"] == 0.0

def test_short_history_no_ratio():
    r = volume_ratio_base_rate({"A": candles([100.0]*10)})
    assert r["candles_checked"] == 0 and r["pct_at_or_above_threshold"] is None

if __name__ == "__main__":
    test_all_below(); test_spike_above(); test_short_history_no_ratio()
    print("3/3 pass")
