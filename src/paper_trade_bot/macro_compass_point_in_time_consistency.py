"""Macro compass point-in-time consistency audit (diagnostic only).

ChatGPT suggestion 2026-12-29 18:56 PKT report: validate the existing
blocked_80plus_gate_intersection_audit_v1 focus with a
MACRO_COMPASS_POINT_IN_TIME_CONSISTENCY check. Compass and candidate
gate data must not be timestamped after the signal, both must use the
same approved macro config version, missing BTC/ETH confirmation is
never bullish confirmation, an unavailable compass is explicit
DATA_INSUFFICIENT, and a later candle never retroactively changes the
original macro decision. A replay that cannot reproduce the original
decision is GATE_DECISION_MISMATCH and the signal is quarantined from
the performance sample. Missing values are NOT_RECORDED, never
invented. Never executes, never relaxes/changes any gate;
QAIDA-TABDEELI: NONE. volume>=3 stays pending Chief's decision.
"""
from __future__ import annotations

import copy
from datetime import datetime

NOT_RECORDED = "NOT_RECORDED"


def _ts(value):
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _status(value):
    if isinstance(value, bool):
        return "PASS" if value else "FAIL"
    if isinstance(value, str) and value.strip().upper() in (
            "PASS", "PASSED", "OK", "FAIL", "FAILED", "REJECT"):
        return "PASS" if value.strip().upper() in ("PASS", "PASSED", "OK") \
            else "FAIL"
    return None


def audit_macro_compass_consistency(records):
    """Audit records; inputs never mutated, originals never overwritten."""
    rows = []
    for record in records or []:
        row = copy.deepcopy(record)
        signal_ts = _ts(row.get("signal_timestamp"))
        compass_ts = _ts(row.get("compass_timestamp"))
        gate_ts = _ts(row.get("candidate_gate_timestamp"))
        original = _status(row.get("macro_status"))
        issues = []

        if row.get("compass_timestamp") is None or \
                row.get("compass_bullish_count") is None:
            verdict = "DATA_INSUFFICIENT"
            issues.append("compass_unavailable")
        elif signal_ts is None or compass_ts is None or gate_ts is None:
            verdict = "DATA_INSUFFICIENT"
            issues.append("timestamp_missing_or_invalid")
        elif compass_ts > signal_ts or gate_ts > signal_ts:
            verdict = "GATE_DECISION_MISMATCH"
            issues.append("future_data_after_signal")
        elif row.get("compass_config_version") is None or \
                row.get("candidate_config_version") is None or \
                row.get("compass_config_version") != \
                row.get("candidate_config_version"):
            verdict = "GATE_DECISION_MISMATCH"
            issues.append("macro_config_version_mismatch")
        elif row.get("btc_eth_confirmation") is None and original == "PASS":
            verdict = "GATE_DECISION_MISMATCH"
            issues.append("missing_confirmation_treated_bullish")
        elif _status(row.get("replay_macro_status")) is not None and \
                original is not None and \
                _status(row.get("replay_macro_status")) != original:
            verdict = "GATE_DECISION_MISMATCH"
            issues.append("replay_does_not_reproduce_original")
        elif original is None:
            verdict = "DATA_INSUFFICIENT"
            issues.append("original_macro_status_missing")
        else:
            verdict = "CONSISTENT"

        # A later revision is recorded, never applied to the original.
        revised = _status(row.get("revised_macro_status"))
        retroactive = bool(revised is not None and original is not None
                           and revised != original)
        if retroactive:
            issues.append("retroactive_change_attempt_ignored")

        row["macro_consistency_verdict"] = verdict
        row["macro_consistency_issues"] = issues
        row["quarantined_from_performance_sample"] = \
            verdict == "GATE_DECISION_MISMATCH"
        row["original_macro_status_preserved"] = \
            original if original is not None else NOT_RECORDED
        for field in ("friction_r", "scout_volume_ratio"):
            if row.get(field) is None:
                row[field] = NOT_RECORDED
        rows.append(row)

    return {
        "version": "macro_compass_point_in_time_consistency_v1",
        "test_name": "MACRO_COMPASS_POINT_IN_TIME_CONSISTENCY",
        "records": rows,
        "consistent": sum(1 for r in rows
                          if r["macro_consistency_verdict"] == "CONSISTENT"),
        "data_insufficient": sum(
            1 for r in rows
            if r["macro_consistency_verdict"] == "DATA_INSUFFICIENT"),
        "gate_decision_mismatch": sum(
            1 for r in rows
            if r["macro_consistency_verdict"] == "GATE_DECISION_MISMATCH"),
        "quarantined": sum(1 for r in rows
                           if r["quarantined_from_performance_sample"]),
        "execution": "NONE",
        "gate_change_allowed": False,
        "qaida_tabdeeli": "NONE",
    }
