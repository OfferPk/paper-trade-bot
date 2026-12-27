"""Audit validation diagnostics (ChatGPT 2026-12-26 20:59 PKT).

Diagnostic only: koi qaida/gate/risk threshold nahi badalta.
Ghayb cost field DATA_GAP hai, zero guess kabhi nahi. Candle touch
auto-fill nahi; NO_FILL/PENDING par P&L aur MFE/MAE None rehte hain.
QAIDA-TABDEELI tajweezein (friction 0.20R, scout 2x, 80+, funding/
choppy, daily risk, anti-chase, cross-exchange 0.5%, coin eligibility)
implement nahi — Chief manzoori + independent out-of-sample lazmi.
"""
import hashlib
import json

AUDIT_VERSION = "audit_validation_v1_2026-12-26"


def dataset_hash(trades):
    payload = json.dumps(trades or [], sort_keys=True, default=str)
    return hashlib.sha256(payload.encode()).hexdigest()


def _cost_total(trade):
    costs = trade.get("costs")
    if isinstance(costs, dict):
        # total_cost maujood ho to wahi; components ke saath jama
        # karna double-count hoga (total_cost_margin_pct bhi bahar).
        if isinstance(costs.get("total_cost"), (int, float)):
            return round(float(costs["total_cost"]), 10), costs
        vals = [v for k, v in costs.items()
                if isinstance(v, (int, float)) and not k.startswith("total")]
        return round(sum(vals), 10) if vals else None, costs
    fees = [trade.get("entry_fee"), trade.get("exit_fee")]
    if all(isinstance(v, (int, float)) for v in fees):
        return round(sum(fees), 10), {"entry_fee": fees[0], "exit_fee": fees[1]}
    return None, {}


def reconcile_trades(trades):
    """Har band trade: gross - total_costs = net, farq exact.

    Gross ya costs ghayb hon to DATA_GAP (zero guess nahi), aur
    kul verdict INSUFFICIENT_DATA rehta hai jab tak sab reconcile
    na hon. Duplicate ID aur missing exit alag ginay jatay hain.
    """
    rows, seen, duplicates, missing_exit = [], {}, [], 0
    for trade in trades or []:
        # Account prefix lazmi: ek hi signal 50x/100x/wallet mein
        # ek event hai, magar har account ki trade alag record hai.
        tid = "{}|{}".format(trade.get("account"), trade.get("signal_id")
                             or "{}|{}".format(trade.get("symbol"),
                                               trade.get("opened_at")))
        if tid in seen:
            duplicates.append(tid)
        seen[tid] = seen.get(tid, 0) + 1
        if trade.get("exit") is None or trade.get("exit_at") is None:
            missing_exit += 1
        gross = trade.get("gross_pnl_before_costs", trade.get("gross_pnl"))
        net = trade.get("pnl", trade.get("net_pnl"))
        total_costs, breakdown = _cost_total(trade)
        diff = None
        if gross is not None and total_costs is not None and net is not None:
            diff = round(float(net) - (float(gross) - total_costs), 10)
        rows.append({
            "trade_id": tid, "symbol": trade.get("symbol"),
            "account": trade.get("account"), "gross_pnl": gross,
            "cost_breakdown": breakdown, "total_costs": total_costs,
            "net_pnl": net, "reconciliation_diff": diff,
            "status": "OK" if diff is not None else "DATA_GAP",
        })
    ok = [r for r in rows if r["status"] == "OK"]
    unexplained = [r for r in ok if abs(r["reconciliation_diff"]) > 1e-6]
    return {
        "audit_version": AUDIT_VERSION,
        "dataset_hash": dataset_hash(trades),
        "trades": len(rows), "reconciled": len(ok),
        "data_gap": len(rows) - len(ok),
        "unexplained_diff_count": len(unexplained),
        "duplicate_ids": duplicates, "missing_exit": missing_exit,
        "verdict": ("RECONCILED" if rows and len(ok) == len(rows)
                    and not unexplained and not duplicates
                    else "INSUFFICIENT_DATA"),
        "rows": rows,
    }


def forensic_signal_record(signal):
    """KAS/QONE jaisay signal ka immutable diagnostic record.

    Execute kabhi nahi hota is record se; counterfactual PENDING
    rehta hai jab tak resolver asal candle data se na bharay.
    Ghayb exact value None (guess nahi).
    """
    return {
        "symbol": signal.get("symbol"), "score": signal.get("score"),
        "friction_r": signal.get("friction_r"),
        "gate_outcome": signal.get("gate_outcome"),
        "rejection_reasons": list(signal.get("rejection_reasons") or []),
        "execution": "none",
        "hypothetical_fill_status": signal.get(
            "hypothetical_fill_status") or "PENDING",
        "counterfactual": {"1h": None, "4h": None, "24h": None,
                           "net_r": None, "status": "PENDING"},
        "audit_version": AUDIT_VERSION,
    }


def rejection_matrix(signals):
    """80+ rejected signals: primary + tamam wajahen alag ginti.

    Overlap wajahen jama karke kul nahi banaya jata; har signal
    ek event hai, 1H/4H/24H usi event ke natijay hain.
    """
    primary, all_reasons, events = {}, {}, 0
    for sig in signals or []:
        reasons = list(sig.get("rejection_reasons") or [])
        if not reasons:
            continue
        events += 1
        primary[reasons[0]] = primary.get(reasons[0], 0) + 1
        for reason in reasons:
            all_reasons[reason] = all_reasons.get(reason, 0) + 1
    return {"events": events, "primary_reason_counts": primary,
            "all_reason_counts": all_reasons,
            "verdict": "INSUFFICIENT_DATA" if events < 30 else "EXPLORATORY"}
