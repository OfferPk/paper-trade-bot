"""Claude Report #52: dashboard delayed tag.

Portfolio ki band trade delayed_signal bucket mein hai to dashboard par
wahi tag nazar aaye, taake jeet waqt-par saboot na samjhi jaye. Sirf
display hai — ledger, balance ya qaida nahi badalta.
"""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]


def test_dashboard_shows_delayed_tag():
    html = (ROOT / "docs/index.html").read_text()
    assert "evidence_bucket=='delayed_signal'" in html
    assert "delayed signal — waqt-par saboot nahi" in html


def test_portfolio_closed_trades_carry_evidence_bucket():
    p = json.loads((ROOT / "docs/library/portfolio.json").read_text())
    for t in p["closed_trades"]:
        assert t.get("evidence_bucket"), t.get("symbol")
