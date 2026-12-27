"""Wallet loss attribution diagnostics — ChatGPT 2026-12-26 04:56 PKT.

Sirf diagnostic: koi gate/checklist/risk qaida tabdeel nahi. Spread agar
record mein nahi to None (execution price mein shamil ho to dobara
subtract nahi — double-count mana hai). Sirf farzi paisa.
"""
from __future__ import annotations

import statistics


def _costs(trade):
    c = trade.get("costs") or {}
    if isinstance(c, (int, float)):
        return {"total_cost": float(c)}
    return c


def wallet_trade_rows(closed_trades):
    rows = []
    for i, t in enumerate(closed_trades):
        c = _costs(t)
        net = float(t.get("net_pnl", t.get("pnl", 0.0)) or 0.0)
        total = float(c.get("total_cost", 0.0) or 0.0)
        gross = float(t["gross_pnl"]) if t.get("gross_pnl") is not None else net + total
        signal = t.get("signal") or {}
        momentum = signal.get("momentum_5m_pct")
        rows.append({
            "trade_id": t.get("trade_id", i),
            "signal_id": t.get("signal_id"),
            "event_id": t.get("event_id"),
            "symbol": t.get("symbol"),
            "direction": t.get("direction", "long"),
            "signal_timestamp": t.get("signal_at"),
            "entry_timestamp": t.get("opened_at"),
            "entry_price": t.get("entry"),
            "exit_timestamp": t.get("exit_at"),
            "exit_price": t.get("exit"),
            "gross_pnl": round(gross, 10),
            "entry_fee": c.get("entry_fee"),
            "exit_fee": c.get("exit_fee"),
            "spread_cost": c.get("spread_cost"),  # None = record nahi, double-count nahi
            "slippage_cost": c.get("slippage_cost"),
            "funding_cost": c.get("funding_cost"),
            "total_cost": round(total, 10),
            "net_pnl": round(net, 10),
            "notional": t.get("notional"),
            "cost_over_notional": (round(total / float(t["notional"]), 10)
                                   if t.get("notional") else None),
            "anti_chase_value": momentum,
            "late_entry_flag": (bool(momentum is not None and float(momentum) > 0.85)),
            "cross_exchange_spread": t.get("cross_exchange_spread"),
            "outcome": t.get("outcome"),
        })
    return rows


def wallet_loss_audit(initial_capital, balance, closed_trades):
    rows = wallet_trade_rows(closed_trades)
    net = sum(r["net_pnl"] for r in rows)
    gross = sum(r["gross_pnl"] for r in rows)
    costs = [r["total_cost"] for r in rows]
    total_cost = sum(costs)
    expected = initial_capital + net
    diff = round(balance - expected, 10)
    def comp(key):
        vals = [r[key] for r in rows if r[key] is not None]
        return round(sum(vals), 10) if vals else None
    late = [r for r in rows if r["late_entry_flag"]]
    other = [r for r in rows if not r["late_entry_flag"]]
    def expectancy(rs):
        return round(sum(r["net_pnl"] for r in rs) / len(rs), 10) if rs else None
    return {
        "closed": len(rows),
        "wins": sum(1 for r in rows if r["net_pnl"] > 0),
        "losses": sum(1 for r in rows if r["net_pnl"] < 0),
        "gross_pnl": round(gross, 10),
        "total_costs": round(total_cost, 10),
        "net_pnl": round(net, 10),
        "gross_minus_costs_equals_net": abs(round(gross - total_cost - net, 10)) < 1e-6,
        "cost_components": {
            "entry_fee": comp("entry_fee"), "exit_fee": comp("exit_fee"),
            "spread_cost": comp("spread_cost"),
            "slippage_cost": comp("slippage_cost"),
            "funding_cost": comp("funding_cost"),
        },
        "cost_per_trade_mean": round(statistics.mean(costs), 10) if costs else None,
        "cost_per_trade_median": round(statistics.median(costs), 10) if costs else None,
        "expected_balance": round(expected, 10),
        "balance": balance,
        "reconciliation_difference": diff,
        "reconciled": abs(diff) < 1e-6,
        "late_entry_count": len(late),
        "late_entry_expectancy": expectancy(late),
        "other_expectancy": expectancy(other),
        "rows": rows,
    }


def gate_attribution(candidates):
    """Har 80+ candidate: primary + all rejection reasons, ek hi event."""
    out = []
    for c in candidates:
        reasons = list(c.get("rejection_reasons") or [])
        out.append({
            "symbol": c.get("symbol"), "score": c.get("score"),
            "event_id": c.get("event_id"),
            "primary_rejection": reasons[0] if reasons else None,
            "all_rejections": reasons,
            "gate_pass": not reasons,
            "counterfactual_1h": c.get("counterfactual_1h", "PENDING"),
            "counterfactual_4h": c.get("counterfactual_4h", "PENDING"),
            "counterfactual_24h": c.get("counterfactual_24h", "PENDING"),
            "hypothetical_fill_is_actual": False,
        })
    return {"candidates": out, "candidate_count": len(out),
            "gate_pass_count": sum(1 for x in out if x["gate_pass"])}


def friction_bridge(initial_capital, balance, closed_trades):
    """P0/P1 ChatGPT 2026-12-26 06:56: gross-to-net bridge, spread double-count nahi."""
    a = wallet_loss_audit(initial_capital, balance, closed_trades)
    gross, costs, net = a["gross_pnl"], a["total_costs"], a["net_pnl"]
    if gross > 0 and net < 0:
        driver = "costs_ne_gross_positive_ko_negative_kiya"
    elif gross < 0 and costs > 0:
        driver = "dono_signal_gross_negative_aur_costs_ne_nuqsan_barhaya"
    elif gross < 0:
        driver = "signal_gross_negative"
    else:
        driver = "gross_aur_net_musbat_ya_sifar"
    notionals = [r["notional"] for r in a["rows"] if r["notional"]]
    return {
        "gross_pnl": gross, "total_costs": costs, "net_pnl": net,
        "bridge_reconciles": a["gross_minus_costs_equals_net"],
        "balance_reconciled": a["reconciled"],
        "reconciliation_difference": a["reconciliation_difference"],
        "cost_components": a["cost_components"],
        "spread_recorded": a["cost_components"]["spread_cost"] is not None,
        "avg_cost_per_closed": a["cost_per_trade_mean"],
        "costs_pct_of_total_notional": (round(costs / sum(notionals) * 100, 10)
                                        if notionals else None),
        "late_entry_count": a["late_entry_count"],
        "late_entry_expectancy": a["late_entry_expectancy"],
        "non_late_expectancy": a["other_expectancy"],
        "loss_driver": driver,
        "qaida_tabdeeli": False,
    }


def scanner_rejection_attribution(candidates):
    """P2: har 80+ candidate ek event; overlap reasons jama karke total nahi."""
    rows, primary_counts, all_counts = [], {}, {}
    for c in candidates:
        reasons = list(c.get("rejection_reasons") or [])
        primary = reasons[0] if reasons else None
        if primary:
            primary_counts[primary] = primary_counts.get(primary, 0) + 1
        for r in reasons:
            all_counts[r] = all_counts.get(r, 0) + 1
        rows.append({
            "symbol": c.get("symbol"), "score": c.get("score"),
            "score_components": c.get("score_components"),
            "primary_rejection": primary, "all_rejection_reasons": reasons,
            "friction_R": c.get("friction_R"), "scout_ratio": c.get("scout_ratio"),
            "regime": c.get("regime"), "event_id": c.get("event_id"),
            "gate_pass": not reasons,
        })
    return {
        "candidate_count": len(rows),
        "gate_pass_count": sum(1 for r in rows if r["gate_pass"]),
        "primary_rejection_counts": primary_counts,
        "all_reason_counts_overlap": all_counts,
        "overlap_counts_must_not_be_summed": True,
        "rows": rows, "qaida_tabdeeli": False,
    }


def sleeve_stats(name, pnls):
    """Har sleeve expectancy/PF alag; combined ratio akela measure nahi."""
    wins = [p for p in pnls if p > 0]
    losses = [p for p in pnls if p < 0]
    gross_win, gross_loss = sum(wins), abs(sum(losses))
    return {
        "sleeve": name, "closed": len(pnls), "wins": len(wins),
        "losses": len(losses),
        "expectancy": round(sum(pnls) / len(pnls), 10) if pnls else None,
        "profit_factor": (round(gross_win / gross_loss, 10)
                          if gross_loss else None),
    }


def benchmark_label(independent_events, completeness_pct=None):
    """80/20 parakh label; chhoti ginti par dawa nahi."""
    if completeness_pct is not None and completeness_pct < 95:
        return "INSUFFICIENT_DATA_COMPLETENESS"
    if independent_events < 30:
        return "INSUFFICIENT_DATA"
    if independent_events < 50:
        return "EXPLORATORY_30_49"
    if independent_events < 100:
        return "INITIAL_COMPARISON_50"
    if independent_events < 200:
        return "STRONGER_VALIDATION_100"
    return "ROBUSTNESS_200_PLUS"
