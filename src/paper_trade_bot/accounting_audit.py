"""Accounting audit diagnostics — ChatGPT suggestion 2026-12-26 02:56 PKT.

Sirf diagnostic hai: koi gate, checklist, risk hadd ya trading qaida
tabdeel nahi hota. Maqsad har account ka hisaab alag aur saaf rakhna,
ek hi market episode ko kai accounts mein independent sample na ginna,
zero 80+ scan ki score distribution dekhna, aur fees/friction ka asar
gross vs net mein alag naapna hai. Sirf farzi paisa.
"""
from __future__ import annotations


def reconcile_account(opening_balance, closing_balance, closed_trades,
                      deposits=0.0, withdrawals=0.0):
    """P0: opening + deposits - withdrawals + net PnL == closing?

    closed_trades: har trade dict jismein net_pnl (ya pnl) ho.
    Open trades is list mein nahi aani chahiyein; caller alag rakhe.
    """
    net = sum(float(t.get("net_pnl", t.get("pnl", 0.0)) or 0.0)
              for t in closed_trades)
    wins = sum(1 for t in closed_trades
               if float(t.get("net_pnl", t.get("pnl", 0.0)) or 0.0) > 0)
    losses = sum(1 for t in closed_trades
                 if float(t.get("net_pnl", t.get("pnl", 0.0)) or 0.0) < 0)
    liquidations = sum(1 for t in closed_trades if t.get("liquidated"))
    expected = opening_balance + deposits - withdrawals + net
    diff = round(closing_balance - expected, 10)
    return {
        "closed": len(closed_trades),
        "wins": wins,
        "losses": losses,
        "breakeven": len(closed_trades) - wins - losses,
        "liquidations": liquidations,
        "net_pnl": round(net, 10),
        "expected_closing": round(expected, 10),
        "closing_balance": closing_balance,
        "difference": diff,
        "reconciled": diff == 0,
        "counts_consistent": wins + losses <= len(closed_trades),
    }


def cluster_events(trades):
    """P1: same asset+direction+event_id = ek hi market episode.

    Har trade mein account_id, trade_id, asset/symbol, direction,
    event_id (ho to) rakha jata hai. Wapsi: event_id -> trade refs,
    aur independent_event_count (accounts ki ginti nahi).
    """
    clusters = {}
    for t in trades:
        asset = t.get("asset") or t.get("symbol") or "?"
        direction = t.get("direction") or "long"
        event_id = t.get("event_id") or f"{asset}:{direction}:unclustered:{t.get('trade_id','?')}"
        clusters.setdefault(event_id, []).append({
            "account_id": t.get("account_id"),
            "trade_id": t.get("trade_id"),
            "asset": asset,
            "direction": direction,
            "status": t.get("status", "closed"),
            "notional": t.get("notional"),
        })
    return {
        "independent_event_count": len(clusters),
        "trade_record_count": len(trades),
        "clusters": clusters,
        "multi_account_events": sum(
            1 for v in clusters.values()
            if len({x["account_id"] for x in v}) > 1),
    }


SCORE_BUCKETS = ("90+", "85-89", "80-84", "70-79", "60-69", "below_60")


def _bucket(score):
    if score >= 90:
        return "90+"
    if score >= 85:
        return "85-89"
    if score >= 80:
        return "80-84"
    if score >= 70:
        return "70-79"
    if score >= 60:
        return "60-69"
    return "below_60"


def score_distribution(scores, universe_count=None, data_valid_count=None):
    """P2: zero 80+ scan audit — distribution, threshold naram nahi."""
    dist = {b: 0 for b in SCORE_BUCKETS}
    for s in scores:
        if s is None:
            continue
        dist[_bucket(float(s))] += 1
    scored = sum(dist.values())
    return {
        "universe_count": universe_count,
        "data_valid_count": data_valid_count,
        "scored_count": scored,
        "score_distribution": dist,
        "score_80_plus_count": dist["90+"] + dist["85-89"] + dist["80-84"],
        "missing_feature_count": (
            None if data_valid_count is None
            else max(0, data_valid_count - scored)),
    }


def fee_attribution(closed_trades):
    """P3: gross vs net, fees ka asar alag. Koi sleeve barhaya nahi jata."""
    gross = fees = net = 0.0
    wins, losses = [], []
    for t in closed_trades:
        n = float(t.get("net_pnl", t.get("pnl", 0.0)) or 0.0)
        f = float(t.get("fees", t.get("total_costs", t.get("costs", 0.0))) or 0.0)
        g = float(t["gross_pnl"]) if t.get("gross_pnl") is not None else n + f
        gross += g
        fees += f
        net += n
        (wins if n > 0 else losses if n < 0 else []).append(n)
    count = len(closed_trades)
    gross_profit = sum(w for w in wins)
    return {
        "closed": count,
        "gross_pnl": round(gross, 10),
        "fees": round(fees, 10),
        "net_pnl": round(net, 10),
        "gross_expectancy": round(gross / count, 10) if count else None,
        "net_expectancy": round(net / count, 10) if count else None,
        "fees_over_gross_profit": (
            round(fees / gross_profit, 10) if gross_profit > 0 else None),
        "average_win": round(sum(wins) / len(wins), 10) if wins else None,
        "average_loss": round(sum(losses) / len(losses), 10) if losses else None,
        "profit_factor": (
            round(gross_profit / abs(sum(losses)), 10)
            if losses and sum(losses) != 0 else None),
    }
