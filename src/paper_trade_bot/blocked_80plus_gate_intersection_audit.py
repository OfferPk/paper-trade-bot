"""Blocked 80+ gate intersection audit v1 (diagnostic only, farzi paisa).

ChatGPT suggestion 2026-12-29 16:56 PKT report: measure how macro and
scout-volume jointly block 80+ candidates, reusing
blocked_80plus_counterfactual_reconciliation_v1 records (no new resolver,
no duplicate ledger). Groups: A macro+scout both fail, B only macro,
C only scout-volume, D macro/scout pass but another gate fails,
E all gates pass. Unknown macro/scout state is DATA_GAP, never guessed.
Never executes, never changes any gate; QAIDA-TABDEELI: NONE. The
volume>=3 shadow proposal stays pending Chief's decision; this audit is
not a test or approval of that threshold. Signal movement is not P&L.
"""
from __future__ import annotations

from .blocked_80plus_counterfactual_reconciliation import (
    HORIZONS, reconcile_blocked_80plus)

GROUPS = ("A", "B", "C", "D", "E")
REQUIRED = ("signal_id", "symbol", "direction", "score",
            "gate_config_hash", "macro_status", "scout_volume_ratio",
            "signal_timestamp", "source_candle_timestamp")
SCOUT_GATE = 2.0  # existing gate, read-only here; never changed


def _macro_fail(row):
    status = row.get("macro_status")
    if isinstance(status, bool):
        return not status
    if isinstance(status, str):
        if status.strip().upper() in ("FAIL", "FAILED", "REJECT"):
            return True
        if status.strip().upper() in ("PASS", "PASSED", "OK"):
            return False
    reasons = row.get("all_rejection_reasons") or []
    if "macro" in reasons:
        return True
    return None  # unknown: DATA_GAP, do not guess a pass


def _scout_fail(row):
    ratio = row.get("scout_volume_ratio")
    if isinstance(ratio, (int, float)) and not isinstance(ratio, bool):
        return ratio < SCOUT_GATE
    if "scout_volume" in (row.get("all_rejection_reasons") or []):
        return True
    return None


def _group(row):
    macro, scout = _macro_fail(row), _scout_fail(row)
    if macro is None or scout is None:
        return None
    if macro and scout:
        return "A"
    if macro:
        return "B"
    if scout:
        return "C"
    other = [r for r in (row.get("all_rejection_reasons") or [])
             if r not in ("macro", "scout_volume")]
    return "D" if other else "E"


def gate_intersection_audit(records):
    """Group reconciled 80+ records; idempotent, inputs never mutated."""
    base = reconcile_blocked_80plus(records)
    rows = []
    for row in base["records"]:
        grouped = dict(row)
        grouped["intersection_group"] = _group(row)
        rows.append(grouped)
    groups = {}
    for name in GROUPS:
        members = [r for r in rows if r["intersection_group"] == name]
        events = {r["event_id"] for r in members}
        resolved = {r["event_id"] for r in members
                    if r["counterfactual_status"] == "RESOLVED"}
        groups[name] = {
            "signals": len(members),
            "independent_events": len(events),
            "resolved_independent_events": len(resolved),
            "horizon_resolved_independent_events": {
                h: len({r["event_id"] for r in members
                        if r["horizons"].get(h) == "RESOLVED"})
                for h in HORIZONS},
            "no_fill_events": len({r["event_id"] for r in members
                                   if r["counterfactual_status"] == "NO_FILL"}),
            # Only verified fills carry P&L (enforced by reconciliation).
            "hypothetical_pnl_verified_only": [
                r["hypothetical_pnl"] for r in members
                if r["hypothetical_pnl"] is not None],
            "verdict": ("OK" if len(resolved) >= 30
                        else "INSUFFICIENT_DATA"),
        }
    total_fields = len(rows) * len(REQUIRED)
    present = sum(1 for r in rows for f in REQUIRED if r.get(f) is not None)
    completeness = (present / total_fields) if total_fields else None
    return {
        "version": "blocked_80plus_gate_intersection_audit_v1",
        "records": rows,
        "groups": groups,
        "data_gap_group_signals": sum(
            1 for r in rows if r["intersection_group"] is None),
        "total_unique_80plus_signals": base["total_unique_80plus_signals"],
        "unique_independent_events": base["unique_independent_events"],
        "completeness": completeness,
        "completeness_ok": bool(completeness is not None
                                and completeness >= 0.95),
        # Clustering accuracy needs labelled ground truth; never invent it.
        "event_clustering_accuracy": None,
        "issues": base["issues"],
        "execution": "NONE",
        "gate_change_allowed": False,
        "qaida_tabdeeli": "NONE",
    }


def gate_intersection_audit_v2(records):
    """v2 (ChatGPT 2026-12-31 00:56 PKT): one row per unique signal with
    the exact audit fields, macro+scout double-fail counted once,
    duplicate signals clustered to one event, CONFIG_MISMATCH when gate
    config versions differ, NO_FILL/DATA_GAP carry no P&L/win-loss,
    horizons separate but not independent events. Diagnostic only;
    execution NONE, QAIDA-TABDEELI: NONE, inputs never mutated."""
    base = gate_intersection_audit(records)
    rows = []
    for r in base["records"]:
        rows.append({
            "signal_id": r.get("signal_id"),
            "event_id": r.get("event_id"),
            "score": r.get("score"),
            "primary_rejection": r.get("primary_rejection_reason"),
            "all_rejections": list(r.get("all_rejection_reasons") or []),
            "gate_config_version": r.get("gate_config_hash"),
            "volume_ratio": r.get("scout_volume_ratio"),
            "friction_r": r.get("friction_R"),
            "macro_state": r.get("macro_status"),
            "horizon_status": dict(r.get("horizons") or {}),
            "counterfactual_status": r.get("counterfactual_status"),
            "intersection_group": r.get("intersection_group"),
            "hypothetical_pnl": r.get("hypothetical_pnl"),
            "signal_timestamp": r.get("signal_timestamp"),
        })
    configs = {r["gate_config_version"] for r in rows
               if r["gate_config_version"] is not None}
    config_mismatch = len(configs) > 1
    fields = ("signal_id", "event_id", "score", "primary_rejection",
              "all_rejections", "gate_config_version", "volume_ratio",
              "friction_r", "macro_state", "horizon_status",
              "counterfactual_status")
    total = len(rows) * len(fields)
    present = sum(1 for r in rows for f in fields
                  if r.get(f) not in (None, [], {}))
    completeness = (present / total) if total else None
    resolved_events = len({r["event_id"] for r in rows
                           if r["counterfactual_status"] == "RESOLVED"})
    verdict = "INSUFFICIENT_DATA"
    if (not config_mismatch and completeness is not None
            and completeness >= 0.95 and resolved_events >= 50
            and not base["issues"]):
        verdict = "OK"
    return {
        "version": "blocked_80plus_gate_intersection_audit_v2",
        "records": rows,
        "groups": base["groups"],
        "total_unique_80plus_signals": base["total_unique_80plus_signals"],
        "unique_independent_events": base["unique_independent_events"],
        "resolved_independent_events": resolved_events,
        "completeness": completeness,
        "completeness_ok": bool(completeness is not None
                                and completeness >= 0.95),
        "event_clustering_accuracy": None,  # needs labelled truth; no guess
        "config_status": "CONFIG_MISMATCH" if config_mismatch else "OK",
        "issues": base["issues"],
        "verdict": verdict,
        "execution": "NONE",
        "gate_change_allowed": False,
        "qaida_tabdeeli": "NONE",
    }


def scout_volume_near_threshold_integrity_audit_v1(
        records, expected_config_version=None):
    """ChatGPT CEO 2026-12-31 03:06 PKT: verify volume-ratio calculation,
    candle timing and the existing 2x scout gate near the threshold
    (UNI 1.986x / QONE 0.874x representative cases) WITHOUT changing the
    threshold. Raw ratio decides, never the rounded display (raw below
    2x displayed as 2.00x is still FAIL). Incomplete-candle volume is
    invalid input, never accepted. Original records immutable, audit
    rows separate, duplicate signal counted once, config mismatch is an
    explicit warning, dry-run mutates no ledger. Diagnostic only;
    execution NONE, QAIDA-TABDEELI: NONE."""
    rows, seen, issues = [], set(), []
    duplicates = 0
    for rec in records or []:
        sid = rec.get("signal_id")
        if sid is not None and sid in seen:
            duplicates += 1
            continue
        if sid is not None:
            seen.add(sid)
        volume = rec.get("volume")
        baseline = rec.get("reference_volume",
                           rec.get("reference_volume_baseline"))
        supplied = rec.get("volume_ratio", rec.get("scout_volume_ratio"))
        computed = None
        if (isinstance(volume, (int, float)) and not isinstance(volume, bool)
                and isinstance(baseline, (int, float))
                and not isinstance(baseline, bool) and baseline > 0):
            computed = volume / baseline
        raw = computed if computed is not None else supplied
        if (computed is not None and isinstance(supplied, (int, float))
                and abs(computed - supplied) > 1e-9):
            issues.append(f"ratio_mismatch:{sid}")
        displayed = rec.get("displayed_volume_ratio")
        if displayed is None and isinstance(raw, (int, float)):
            displayed = round(raw, 2)
        complete = rec.get("candle_complete", rec.get("is_closed_candle"))
        config = rec.get("gate_config_version",
                         rec.get("gate_config_hash"))
        other = rec.get("other_gates_pass")
        if complete is False:
            status, scout, eligible = "INVALID", "REJECT_INVALID_INPUT", False
            issues.append(f"incomplete_candle:{sid}")
        elif not isinstance(raw, (int, float)) or isinstance(raw, bool):
            status, scout, eligible = "DATA_GAP", None, None
            issues.append(f"missing_volume_ratio:{sid}")
        else:
            status = "OK"
            scout = "PASS" if raw >= SCOUT_GATE else "FAIL"
            if scout == "FAIL" or other is False:
                eligible = False
            elif other is True:
                eligible = True
            else:
                eligible = None  # other gates unknown: never guess a pass
        if isinstance(raw, (int, float)) and not isinstance(raw, bool):
            band = ("at_or_above_2x" if raw >= SCOUT_GATE
                    else "near_threshold_below_2x" if raw >= 1.9
                    else "below_2x")
        else:
            band = None
        rows.append({
            "signal_id": sid, "symbol": rec.get("symbol"),
            "signal_timestamp": rec.get("signal_timestamp"),
            "source_candle_timestamp": rec.get("source_candle_timestamp"),
            "candle_complete": complete,
            "volume_at_signal": volume,
            "reference_volume_baseline": baseline,
            "raw_volume_ratio": raw,
            "supplied_volume_ratio": supplied,
            "displayed_volume_ratio": displayed,
            "gate_threshold": SCOUT_GATE,
            "scout_gate_decision": scout,
            "other_gates_pass": other,
            "overall_eligible": eligible,
            "band": band, "status": status,
            "gate_config_version": config,
        })
    configs = {r["gate_config_version"] for r in rows
               if r["gate_config_version"] is not None}
    config_mismatch = len(configs) > 1 or (
        expected_config_version is not None and bool(configs)
        and configs != {expected_config_version})
    if config_mismatch:
        issues.append("CONFIG_MISMATCH")
    fields = ("signal_id", "symbol", "signal_timestamp",
              "source_candle_timestamp", "candle_complete",
              "volume_at_signal", "reference_volume_baseline",
              "raw_volume_ratio", "displayed_volume_ratio",
              "gate_config_version")
    total = len(rows) * len(fields)
    present = sum(1 for r in rows for f in fields if r.get(f) is not None)
    completeness = (present / total) if total else None
    verdict = "INSUFFICIENT_DATA"
    if (len(rows) >= 50 and not issues and completeness is not None
            and completeness >= 0.95):
        verdict = "OK"
    return {
        "version": "scout_volume_near_threshold_integrity_audit_v1",
        "records": rows,
        "total_unique_signals": len(rows),
        "duplicate_signals_ignored": duplicates,
        "below_2x": sum(1 for r in rows
                         if r["scout_gate_decision"] == "FAIL"),
        "at_or_above_2x": sum(1 for r in rows
                              if r["scout_gate_decision"] == "PASS"),
        "near_threshold_below_2x": sum(
            1 for r in rows if r["band"] == "near_threshold_below_2x"),
        "completeness": completeness,
        "completeness_ok": bool(completeness is not None
                                and completeness >= 0.95),
        "config_status": "CONFIG_MISMATCH" if config_mismatch else "OK",
        "issues": issues,
        "verdict": verdict,
        "execution": "NONE",
        "ledger_mutation": False,
        "gate_change_allowed": False,
        "qaida_tabdeeli": "NONE",
    }
