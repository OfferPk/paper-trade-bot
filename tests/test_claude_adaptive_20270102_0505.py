import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))
from paper_trade_bot.diagnostics import size_version_record

def test_new_size_version():
    r = size_version_record(margin_usdt=100, leverage=5, net_pnl=-7.65, risk_usdt=6.8)
    assert r["size_version"] == "margin100_5x_v2"
    assert r["notional_usdt"] == 500
    assert r["net_r"] == round(-7.65 / 6.8, 6)

def test_old_size_version():
    r = size_version_record(margin_usdt=20, leverage=5, net_pnl=-1.53, risk_usdt=1.36)
    assert r["size_version"] == "margin20_v1"
    assert r["notional_usdt"] == 100

def test_open_trade_net_r_none():
    assert size_version_record(margin_usdt=100, leverage=5)["net_r"] is None
