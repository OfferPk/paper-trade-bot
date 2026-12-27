"""Dry-run signal audit (diagnostic only, paper/shadow).

ChatGPT guide suggestion 2026-12-26: DRY_RUN_PASS signal ka immutable
audit record, aur regression guard ke dry-run ledger/balance/open-count/
trade-count tabdeel na kar sake. Koi qaida tabdeel nahi, koi trade nahi.
"""
import copy
import hashlib
import json

AUDIT_FIELDS = [
    "signal_id", "event_id", "asset", "signal_timestamp_utc", "score",
    "score_components", "checklist_version", "gate_config_version",
    "trend_direction", "anti_chase_value", "friction_R",
    "scout_volume_ratio", "regime", "stop_distance",
    "cross_exchange_difference", "gate_evaluation_trace", "decision",
]

def build_signal_audit_record(signal: dict) -> dict:
    """Immutable audit record; ghayb field None, kabhi andaza nahi."""
    record = {f: copy.deepcopy(signal.get(f)) for f in AUDIT_FIELDS}
    if record["decision"] is None:
        record["decision"] = "DRY_RUN_PASS"
    payload = json.dumps(record, sort_keys=True, default=str)
    record["record_hash"] = hashlib.sha256(payload.encode()).hexdigest()
    return record

def ledger_snapshot(account: dict) -> dict:
    return {
        "balance": account.get("balance", account.get("cash")),
        "open_count": len(account.get("open_trades") or ([account["open_trade"]] if account.get("open_trade") else [])),
        "closed_count": len(account.get("closed_trades") or []),
    }

def dry_run_isolation_ok(before: dict, after: dict) -> bool:
    """Dry-run ke baad balance/open/closed ginti bilkul wahi hon."""
    return ledger_snapshot(before) == ledger_snapshot(after)
