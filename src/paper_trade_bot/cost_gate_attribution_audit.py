"""Cost + gate-attribution audit (ChatGPT 2026-12-28 09:00).

DIAGNOSTIC ONLY. Rejected 80+ candidates stay counterfactual observations:
no hypothetical execution, no ledger/gate/win-loss mutation. Missing cost
components stay None (DATA_GAP, never zero), overlapping rejection reasons
keep all labels but count as one independent event, limit-touch is not a
fill. QAIDA-TABDEELI: NONE — gates unchanged.
"""
import copy

HORIZONS = ("1H", "4H", "24H")
COST_COMPONENTS = ("spread", "slippage", "fees", "funding", "other")
MIN_INDEPENDENT = 100
MIN_COMPLETENESS = 0.95
MIN_CLUSTERING = 0.95


def gate_attribution_audit(candidates):
    """Per-candidate attribution; input read-only."""
    rows = copy.deepcopy(list(candidates))
    seen, out, duplicates = set(), [], 0
    for rec in rows:
        key = rec.get("signal_id")
        if key is not None and key in seen:
            duplicates += 1
            continue
        if key is not None:
            seen.add(key)
        reasons = list(rec.get("all_rejection_reasons") or [])
        out.append({
            "symbol": rec.get("symbol"),
            "event_id": rec.get("event_id"),
            "score": rec.get("effective_score", rec.get("raw_score")),
            "friction_r": rec.get("friction_r"),
            "volume_ratio": rec.get("volume_ratio"),
            "rejection_reasons": reasons,
            "multi_gate": len(reasons) > 1,
            "execution_assumed": False,
            "counterfactual_only": True,
        })
    events = {r["event_id"] for r in out if r["event_id"]}
    return {"candidates": out, "duplicates_skipped": duplicates,
            "independent_events": len(events),
            "uncertain_events": sum(1 for r in out if not r["event_id"])}


def cost_decomposition_audit(timeframes):
    """Reconcile gross/costs/net per timeframe; missing component -> None."""
    result = {}
    for tf, data in timeframes.items():
        components = {name: (data.get("costs") or {}).get(name)
                      for name in COST_COMPONENTS}
        missing = [n for n, v in components.items() if v is None]
        total_cost = (None if missing else sum(components.values()))
        gross, reported_net = data.get("gross"), data.get("net")
        net = (None if gross is None or total_cost is None
               else gross - total_cost)
        double_count = bool(
            reported_net is not None and net is not None
            and abs(reported_net - net) > 1e-6)
        result[tf] = {
            "gross": gross, "cost_components": components,
            "missing_components": missing, "total_cost": total_cost,
            "net": net, "reported_net": reported_net,
            "reconciliation_gap": (None if reported_net is None
                                   or net is None
                                   else reported_net - net),
            "double_count_suspected": double_count,
            "status": "DATA_GAP" if missing else "RECONCILED",
        }
    return result


def horizon_resolver_audit(records):
    """1H/4H/24H statuses separate; one event counted once per horizon."""
    rows = copy.deepcopy(list(records))
    horizons = {}
    for horizon in HORIZONS:
        statuses, counted, net_rs = {}, set(), []
        for rec in rows:
            res = (rec.get("horizon_results") or {}).get(horizon) or {}
            status = res.get("status") or "PENDING"
            if res.get("fill_status") == "LIMIT_TOUCH":
                status = "FILL_UNVERIFIED"
            statuses[status] = statuses.get(status, 0) + 1
            event = rec.get("event_id")
            if (status == "RESOLVED" and event
                    and event not in counted
                    and res.get("fill_status") in (None, "FILLED")
                    and res.get("net_r") is not None):
                counted.add(event)
                net_rs.append(res["net_r"])
        horizons[horizon] = {
            "statuses": statuses,
            "independent_resolved": len(counted),
            "net_expectancy_r": (sum(net_rs) / len(net_rs)
                                 if net_rs else None),
        }
    return horizons


def validation_verdict(independent_resolved, completeness, clustering,
                       out_of_sample):
    """Gate-change conclusion only past every evidence bar."""
    checks = {
        "independent_100_plus": independent_resolved >= MIN_INDEPENDENT,
        "completeness_95_plus": completeness >= MIN_COMPLETENESS,
        "clustering_95_plus": clustering >= MIN_CLUSTERING,
        "out_of_sample": bool(out_of_sample),
    }
    return {"checks": checks,
            "verdict": ("ELIGIBLE_FOR_REVIEW" if all(checks.values())
                        else "INSUFFICIENT_DATA"),
            "gate_change_allowed": False}  # Chief approval still required
