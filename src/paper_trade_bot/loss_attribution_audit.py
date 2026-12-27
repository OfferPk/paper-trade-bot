"""Loss/cost attribution audit (diagnostic only, ChatGPT 2026-12-26 18:56).

Qaida nahi badalta: 80+, friction 0.20R, scout volume 2x, choppy
no-trade, anti-chase, cross-exchange 0.5%, daily risk, martingale
mana — sab barqarar. Volume>=3 sirf offline diagnostic cohort hai,
eligibility threshold nahi (QAIDA-TABDEELI Chief manzoori lazmi).
Ghayb cost field DATA_GAP hai, zero guess kabhi nahi. Limit touch
auto-fill nahi: FILL / PARTIAL_FILL / NO_FILL alag rehte hain, aur
NO_FILL par koi trade P&L ya MFE/MAE nahi banta.
"""

COST_FIELDS = ("fees", "spread_cost", "slippage_cost")
FILL_STATUSES = ("FILL", "PARTIAL_FILL", "NO_FILL", "PENDING")


def trade_cost_bridge(trade):
    """Ek band trade ka gross -> costs -> net bridge, exact.

    Koi cost field ghayb ho to woh None aur status DATA_GAP;
    total_costs tabhi banta hai jab teeno fields maujood hon.
    Reconciliation: net == gross - total_costs, farq exact report.
    """
    gross = trade.get("gross_pnl")
    net = trade.get("net_pnl")
    costs = {field: trade.get(field) for field in COST_FIELDS}
    missing = [f for f, v in costs.items() if v is None]
    total_costs = (round(sum(float(v) for v in costs.values()), 10)
                   if not missing else None)
    expected_net = (round(float(gross) - total_costs, 10)
                    if gross is not None and total_costs is not None
                    else None)
    diff = (round(float(net) - expected_net, 10)
            if net is not None and expected_net is not None else None)
    return {
        "symbol": trade.get("symbol"),
        "gross_pnl": gross,
        "fees": costs["fees"],
        "spread_cost": costs["spread_cost"],
        "slippage_cost": costs["slippage_cost"],
        "total_costs": total_costs,
        "net_pnl": net,
        "expected_net": expected_net,
        "reconciliation_diff": diff,
        "status": "DATA_GAP" if missing or gross is None else "OK",
        "missing_fields": missing,
    }


def _bucket_stats(trades):
    wins = [t for t in trades if (t.get("net_pnl") or 0) > 0]
    losses = [t for t in trades if (t.get("net_pnl") or 0) < 0]
    gross = sum(float(t["gross_pnl"]) for t in trades
                if t.get("gross_pnl") is not None)
    net = sum(float(t["net_pnl"]) for t in trades
              if t.get("net_pnl") is not None)
    win_sum = sum(float(t["net_pnl"]) for t in wins)
    loss_sum = sum(float(t["net_pnl"]) for t in losses)
    n = len(trades)
    return {
        "trades": n,
        "win": len(wins),
        "lose": len(losses),
        "gross_pnl": round(gross, 10),
        "net_pnl": round(net, 10),
        "costs_implied": round(gross - net, 10),
        "gross_expectancy": round(gross / n, 10) if n else None,
        "net_expectancy": round(net / n, 10) if n else None,
        "profit_factor": (round(win_sum / abs(loss_sum), 10)
                          if loss_sum else None),
        "avg_win": round(win_sum / len(wins), 10) if wins else None,
        "avg_loss": round(loss_sum / len(losses), 10) if losses else None,
    }


def loss_attribution(trades, group_by="symbol"):
    """Band trades ko coin/month/regime/direction/exit par baanto.

    Sirf diagnostic: koi coin exclude nahi hota, koi qaida nahi
    badalta. Ghayb group key "DATA_GAP" bucket mein jati hai.
    """
    groups = {}
    for trade in trades or []:
        key = trade.get(group_by)
        groups.setdefault("DATA_GAP" if key is None else str(key),
                          []).append(trade)
    return {key: _bucket_stats(rows) for key, rows in sorted(groups.items())}


def volume_cohort(ratio):
    """Offline diagnostic label; 2x gate aur eligibility barqarar."""
    if ratio is None:
        return None
    ratio = float(ratio)
    if ratio < 1.0:
        return "below_1x"
    if ratio < 2.0:
        return "1x_to_below_2x"
    if ratio < 3.0:
        return "2x_to_below_3x"
    return "3x_plus_diagnostic_only"


def volume_cohort_attribution(trades):
    """Volume bands ka matched diagnostic muqabla (execute nahi)."""
    rows = []
    for trade in trades or []:
        row = dict(trade)
        row["volume_cohort"] = volume_cohort(trade.get("volume_ratio"))
        rows.append(row)
    return loss_attribution(rows, group_by="volume_cohort")


def counterfactual_record(signal):
    """80+ gates-pass signal ka immutable counterfactual record.

    IOUSDT jaisay dry-run signal par execute nahi hota; sirf record
    banta hai. NO_FILL/PENDING par P&L aur MFE/MAE None rehte hain,
    1H/4H/24H natija resolver baad mein bharta hai, guess nahi.
    """
    status = signal.get("hypothetical_fill_status") or "PENDING"
    if status not in FILL_STATUSES:
        status = "PENDING"
    filled = status in ("FILL", "PARTIAL_FILL")
    return {
        "symbol": signal.get("symbol"),
        "signal_timestamp_utc": signal.get("signal_timestamp_utc"),
        "score": signal.get("score"),
        "friction_r": signal.get("friction_r"),
        "volume_ratio": signal.get("volume_ratio"),
        "regime": signal.get("regime"),
        "gate_versions": signal.get("gate_versions"),
        "hypothetical_fill_status": status,
        "executed": False,
        "net_pnl": signal.get("net_pnl") if filled else None,
        "mfe_r": signal.get("mfe_r") if filled else None,
        "mae_r": signal.get("mae_r") if filled else None,
        "net_r_1h": signal.get("net_r_1h"),
        "net_r_4h": signal.get("net_r_4h"),
        "net_r_24h": signal.get("net_r_24h"),
    }
