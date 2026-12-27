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
