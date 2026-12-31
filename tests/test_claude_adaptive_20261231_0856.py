"""Claude Report #51: paper1000 farq audit.

$1000 portfolio (docs/library/portfolio.json, Chief hukm 2026-12-30) aur
paper 1000->10000 (data/paper_1000_to_10000.json, 2026-12-27 trader library)
do alag ledgers hain. Portfolio danger trades se sync hota hai jo start ke
baad khulay hon; balance = 1000 + band trades ka net. Haath se balance
badalna mana hai — yeh test wahi invariant pakarta hai.
"""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]


def load(rel):
    return json.loads((ROOT / rel).read_text())


def test_portfolio_balance_invariant():
    p = load("docs/library/portfolio.json")
    net = round(sum(t.get("pnl", 0) for t in p["closed_trades"]), 6)
    assert p["net_pnl"] == net
    assert p["balance"] == round(1000 + net, 6)
    assert p["total_win"] + p["total_lose"] + p.get("total_breakeven", 0) == len(p["closed_trades"])


def test_two_1000_ledgers_are_distinct():
    portfolio = load("docs/library/portfolio.json")
    paper = load("data/paper_1000_to_10000.json")
    assert portfolio["started_at_pkt"] != paper["created_pkt"]
    # paper 1000->10000 apni ginti rakhta hai; portfolio ki trade is mein nahi ghusti
    assert paper["balance"] == round(paper["start_balance"] + sum(
        t.get("pnl", 0) for t in paper["closed_trades"]), 6)
