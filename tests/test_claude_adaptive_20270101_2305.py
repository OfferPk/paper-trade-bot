"""Claude CFO 2027-01-01 23:05: portfolio milan.

$1000 portfolio design se sirf danger-skill ledger se sync hota hai;
cohort (15m/30m/60m) trades is mein nahi aatin, woh alag report hoti
hain. Balance hamesha 1000 + shamil band trades ka net hona chahiye,
haath se kabhi nahi badla jata.
"""
import json
from pathlib import Path

from paper_trade_bot.portfolio import line, load_portfolio, sync_portfolio

ROOT = Path(__file__).resolve().parents[1]


def test_balance_is_1000_plus_included_net():
    p = load_portfolio()
    net = round(sum(t.get("pnl", 0) for t in p["closed_trades"]), 6)
    assert p["net_pnl"] == net
    assert p["balance"] == round(1000.0 + net, 6)


def test_cohort_trades_not_in_portfolio():
    p = load_portfolio()
    included = {(t["symbol"], t.get("opened_at_pkt")) for t in p["closed_trades"]}
    cohorts = json.loads((ROOT / "data" / "cohorts.json").read_text())["cohorts"]
    for cohort in cohorts.values():
        for t in cohort["closed_trades"]:
            assert (t["symbol"], t.get("opened_at")) not in included


def test_line_labels_danger_only():
    assert "sirf danger-skill trades, cohort alag" in line(load_portfolio())


def test_sync_idempotent_no_double_count():
    p = load_portfolio()
    danger = json.loads((ROOT / "data" / "danger_skills.json").read_text())
    before = (p["balance"], p["total_trade"], len(p["closed_trades"]))
    sync_portfolio(p, danger)
    sync_portfolio(p, danger)
    assert (p["balance"], p["total_trade"], len(p["closed_trades"])) == before
