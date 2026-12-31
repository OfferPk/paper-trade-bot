"""Candidate trace audit (diagnostic only, ChatGPT 2026-12-26 12:56).

Qaida nahi badalta: 80+, friction 0.20R, scout volume 2x, choppy
no-trade, anti-chase, cross-exchange 0.5%, daily risk, martingale
mana — sab barqarar. Yeh module sirf raw/effective score, gate
matrix, scout-volume cohort aur event clustering ka saboot jama
karta hai. Ghayb field None rehti hai, guess kabhi nahi.
"""

SCOUT_GATE = 2.0
MIN_INDEPENDENT = 100
MIN_COMPLETENESS = 0.95

_TRACE_FIELDS = (
    "signal_id", "event_id", "symbol", "signal_timestamp_utc",
    "raw_score", "effective_score", "shadow_cap", "regime",
    "regime_engine_version", "scout_volume_ratio", "volume_lookback",
    "volume_baseline", "candle_timestamp", "candle_complete",
    "friction_r", "primary_rejection_reason", "all_rejection_reasons",
    "hypothetical_fill_status", "net_r_1h", "net_r_4h", "net_r_24h",
)

_GATES = ("choppy", "macro", "scout_volume", "friction", "stop_cap")


def scout_volume_cohort(ratio):
    """Diagnostic cohort; 2x gate barqarar, yeh sirf label hai."""
    if ratio is None:
        return None
    ratio = float(ratio)
    if ratio < 0.5:
        return "very_low_below_0.5x"
    if ratio < 1.0:
        return "low_0.5_0.99x"
    if ratio < 1.5:
        return "moderate_1.0_1.49x"
    if ratio < SCOUT_GATE:
        return "near_threshold_1.5_below_2x"
    return "control_2x_plus"


def _gate_state(candidate, gate):
    reasons = candidate.get("all_rejection_reasons")
    if reasons is None:
        return None  # unknown, guess nahi
    return "fail" if gate in reasons else "pass"


def candidate_trace_matrix(candidates):
    """Har candidate ek row, overlapping wajahen alag columns mein.

    Candidate ginti ek martaba; raw-effective farq exact; ghayb
    field None. Event clustering: same symbol+direction+episode
    ek independent event.
    """
    rows = []
    events = set()
    present = 0
    total_fields = 0
    for cand in candidates or []:
        row = {field: cand.get(field) for field in _TRACE_FIELDS}
        raw, eff = row["raw_score"], row["effective_score"]
        row["raw_minus_effective"] = (
            round(float(raw) - float(eff), 10)
            if raw is not None and eff is not None else None)
        row["shadow_cap_applied"] = (
            None if row["shadow_cap"] is None else True)
        row["scout_volume_cohort"] = scout_volume_cohort(
            row["scout_volume_ratio"])
        row["gates"] = {gate: _gate_state(cand, gate) for gate in _GATES}
        row["final_decision"] = cand.get("final_decision", "rejected")
        episode = cand.get("episode_id") or cand.get("event_id")
        if row["symbol"] is not None and episode is not None:
            events.add((row["symbol"], cand.get("direction"), episode))
        for field in _TRACE_FIELDS:
            total_fields += 1
            if row[field] is not None:
                present += 1
        rows.append(row)
    completeness = (present / total_fields) if total_fields else 0.0
    independent = len(events)
    verdict = (
        "READY_FOR_REVIEW"
        if independent >= MIN_INDEPENDENT
        and completeness >= MIN_COMPLETENESS
        else "INSUFFICIENT_DATA")
    return {
        "candidates": rows,
        "candidate_count": len(rows),
        "independent_events": independent,
        "completeness": round(completeness, 6),
        "verdict": verdict,
        "scout_gate_unchanged": SCOUT_GATE,
        "rule_change": None,
    }


_BANDS = ("very_low_below_0.5x", "low_0.5_0.99x", "moderate_1.0_1.49x",
          "near_threshold_1.5_below_2x", "control_2x_plus")
_REQUIRED = ("event_id", "symbol", "regime", "scout_volume_ratio",
             "hypothetical_fill_status", "net_r_1h", "net_r_4h", "net_r_24h")


def scout_volume_rejection_quality_reconciliation(records):
    """ChatGPT 2026-12-31 diagnostic: scout-volume bands reconcile.

    Gate 2x unchanged. Duplicate event_id ek baar, NO_FILL/PENDING
    kabhi profit/loss nahi (net R None), incomplete/future candle
    invalid, ghayb cost par net check None (zero guess nahi),
    double-counted cost flag. Band verdict: resolved <30 ya
    completeness <95% to INSUFFICIENT_DATA; exploratory target 50.
    """
    seen, unique, duplicates = set(), [], 0
    for rec in records or []:
        eid = rec.get("event_id")
        if eid is not None and eid in seen:
            duplicates += 1
            continue
        if eid is not None:
            seen.add(eid)
        unique.append(rec)
    bands = {b: [] for b in _BANDS}
    invalid = no_fill = pending = resolved_total = 0
    cost_flags = []
    for rec in unique:
        ratio = rec.get("scout_volume_ratio", rec.get("volume_ratio"))
        band = scout_volume_cohort(ratio)
        status = str(rec.get("hypothetical_fill_status")
                     or rec.get("fill_status") or "").upper()
        sig, out = rec.get("signal_timestamp_utc"), rec.get("outcome_timestamp_utc")
        bad_candle = (rec.get("candle_complete") is False
                      or (sig and out and str(out) <= str(sig)))
        fees, spread, slip = (rec.get("fees_r"), rec.get("spread_r"),
                              rec.get("slippage_r"))
        total_cost = rec.get("total_cost_r")
        if None in (fees, spread, slip) or total_cost is None:
            cost_check = None
        else:
            cost_check = abs((fees + spread + slip) - total_cost) <= 1e-9
            if not cost_check:
                cost_flags.append(rec.get("event_id"))
        if bad_candle:
            invalid += 1
            kind = "invalid"
        elif status == "NO_FILL":
            no_fill += 1
            kind = "no_fill"
        elif status != "FILLED" or rec.get("net_r_24h") is None:
            pending += 1
            kind = "pending"
        else:
            resolved_total += 1
            kind = "resolved"
        if band is not None:
            bands[band].append((rec, kind, cost_check))
    out_bands = {}
    for band, items in bands.items():
        resolved = [r for r, k, _ in items if k == "resolved"]
        nets = [float(r["net_r_24h"]) for r in resolved]
        present = sum(1 for r, _, _ in items for f in _REQUIRED
                      if (r.get(f) if f != "scout_volume_ratio" else
                          r.get(f, r.get("volume_ratio"))) is not None)
        completeness = present / (len(items) * len(_REQUIRED)) if items else 0.0
        gains = sum(n for n in nets if n > 0)
        losses = -sum(n for n in nets if n < 0)
        cum = peak = max_dd = 0.0
        for n in nets:
            cum += n
            peak = max(peak, cum)
            max_dd = max(max_dd, peak - cum)
        def _conc(key):
            vals = [r.get(key) for r, _, _ in items if r.get(key)]
            return (round(max(vals.count(v) for v in set(vals)) / len(vals), 6)
                    if vals else None)
        out_bands[band] = {
            "independent_events": len(items),
            "resolved": len(resolved),
            "completeness": round(completeness, 6),
            "expectancy_net_r_24h": (round(sum(nets) / len(nets), 10)
                                     if nets else None),
            "profit_factor": (round(gains / losses, 10) if losses else None),
            "max_drawdown_r": round(max_dd, 10) if nets else None,
            "coin_concentration": _conc("symbol"),
            "regime_concentration": _conc("regime"),
            "exploratory_target": 50,
            "verdict": ("READY_FOR_REVIEW" if len(resolved) >= 30
                        and completeness >= MIN_COMPLETENESS
                        else "INSUFFICIENT_DATA"),
        }
    return {
        "version": "scout_volume_rejection_quality_reconciliation_v1",
        "input_records": len(records or []),
        "unique_events": len(unique),
        "duplicate_events_skipped": duplicates,
        "invalid_candle": invalid, "no_fill": no_fill,
        "pending": pending, "resolved": resolved_total,
        "reconciled": (len(unique) == invalid + no_fill + pending
                       + resolved_total),
        "cost_double_count_flags": cost_flags,
        "bands": out_bands,
        "scout_gate_unchanged": SCOUT_GATE,
        "rule_change": None,
    }


def scout_volume_rejection_vs_pass_quality_audit(records):
    """ChatGPT 2026-12-31 20:56 diagnostic: rejected bands vs pass.

    Scout-volume 2x gate unchanged, rule_change None. All-gates-pass
    observations (e.g. SOL dry-run) alag group mein hain, rejected
    bands se mix nahi. Same symbol+direction+episode ek independent
    event; duplicate event_id ek baar. NO_FILL/PENDING net R nahi
    banta, delayed record timely evidence se bahar (alag ginti),
    ghayb horizon None (zero guess nahi). Har horizon 1H/4H/24H
    alag expectancy/PF/DD. Band verdict: 50 independent resolved
    exploratory target; 30 se kam ya completeness <95% to
    INSUFFICIENT_DATA.
    """
    seen_events, seen_episodes, unique = set(), set(), []
    duplicates = clustered = 0
    for rec in records or []:
        eid = rec.get("event_id")
        if eid is not None and eid in seen_events:
            duplicates += 1
            continue
        episode = rec.get("episode_id") or eid
        key = None
        if rec.get("symbol") is not None and episode is not None:
            key = (rec.get("symbol"), rec.get("direction"), episode)
        if key is not None and key in seen_episodes:
            clustered += 1
            continue
        if eid is not None:
            seen_events.add(eid)
        if key is not None:
            seen_episodes.add(key)
        unique.append(rec)

    def _is_pass(rec):
        if rec.get("all_gates_pass") is True:
            return True
        return str(rec.get("final_decision") or "").lower() in (
            "pass", "dry_run_pass", "all_gates_pass", "gates_pass")

    groups = {b: [] for b in _BANDS}
    groups["all_gates_pass"] = []
    delayed_excluded = 0
    for rec in unique:
        if rec.get("delayed") is True:
            delayed_excluded += 1
            continue
        if _is_pass(rec):
            groups["all_gates_pass"].append(rec)
            continue
        band = scout_volume_cohort(
            rec.get("scout_volume_ratio", rec.get("volume_ratio")))
        if band is not None:
            groups[band].append(rec)

    def _horizon(items, field):
        nets = []
        for rec in items:
            status = str(rec.get("hypothetical_fill_status")
                         or rec.get("fill_status") or "").upper()
            if status in ("NO_FILL", "PENDING"):
                continue
            if rec.get(field) is not None:
                nets.append(float(rec[field]))
        gains = sum(n for n in nets if n > 0)
        losses = -sum(n for n in nets if n < 0)
        cum = peak = max_dd = 0.0
        for n in nets:
            cum += n
            peak = max(peak, cum)
            max_dd = max(max_dd, peak - cum)
        return {
            "resolved": len(nets),
            "expectancy_net_r": (round(sum(nets) / len(nets), 10)
                                 if nets else None),
            "profit_factor": (round(gains / losses, 10)
                              if losses else None),
            "max_drawdown_r": round(max_dd, 10) if nets else None,
        }

    out = {}
    for name, items in groups.items():
        present = sum(
            1 for r in items for f in _REQUIRED
            if (r.get(f) if f != "scout_volume_ratio"
                else r.get(f, r.get("volume_ratio"))) is not None)
        completeness = (present / (len(items) * len(_REQUIRED))
                        if items else 0.0)
        horizons = {h: _horizon(items, f"net_r_{h}")
                    for h in ("1h", "4h", "24h")}
        resolved_24h = horizons["24h"]["resolved"]
        def _conc(key):
            vals = [r.get(key) for r in items if r.get(key)]
            return (round(max(vals.count(v) for v in set(vals))
                          / len(vals), 6) if vals else None)
        out[name] = {
            "independent_events": len(items),
            "completeness": round(completeness, 6),
            "horizons": horizons,
            "coin_concentration": _conc("symbol"),
            "regime_concentration": _conc("regime"),
            "exploratory_target": 50,
            "verdict": ("READY_FOR_REVIEW"
                        if resolved_24h >= 50
                        and completeness >= MIN_COMPLETENESS
                        else "INSUFFICIENT_DATA"),
        }
    total = len(records or [])
    clustering_accuracy = (
        round((total - duplicates) / total, 6) if total else None)
    return {
        "version": "scout_volume_rejection_vs_pass_quality_audit_v1",
        "input_records": total,
        "unique_events": len(unique),
        "duplicate_events_skipped": duplicates,
        "clustered_overlaps_skipped": clustered,
        "delayed_excluded_from_timely": delayed_excluded,
        "clustering_accuracy": clustering_accuracy,
        "groups": out,
        "scout_gate_unchanged": SCOUT_GATE,
        "rule_change": None,
    }
