"""Claude CFO 2027-01-01 17:11 QAIDON KE ANDAR: cli.py chhue baghair observer.

Scan ke maujooda log (continuous-scan.jsonl) ko sirf parhta hai, scanner
dobara nahi chalata, signal/entry function nahi bulata, apni alag ledger
likhta hai. Status ok/missed_scan/error/unknown; output se sabit na ho
to ok nahi. Per-coin candle waqt log mein nahi, is liye per-coin status
unknown rehta hai (jhoota ok nahi). Paper only, qaida nahi badalta.
"""
import json
from datetime import datetime, timezone, timedelta

PKT = timezone(timedelta(hours=5))


def observe(rows, expected_slots, source="manual", recorded_at=None):
    recorded_at = recorded_at or datetime.now(PKT).isoformat()
    """Har expected slot ka ek record; duplicate slot doosra record nahi."""
    by_slot = {}
    for row in rows:
        if row.get("command") != "cohort-scan" or row.get("event") != "job_finish":
            continue
        slot = row.get("slot_start_pkt")
        if slot and slot not in by_slot:
            by_slot[slot] = row
    records = []
    for slot in expected_slots:
        row = by_slot.get(slot)
        if row is None:
            records.append({"slot_start_pkt": slot, "status": "missed_scan",
                            "per_coin_status": "unknown",
                            "backfilled_into_count": False, "recorded_at": recorded_at,
                            "source": source, "counts_toward_24h": source == "timer",
                            "health": "incomplete", "paper_only": True})
            continue
        if row.get("status") == "completed" and row.get("exit_code") == 0:
            status = "ok"
        elif row.get("status") == "skipped_duplicate":
            status = "unknown"  # asal scan is record se sabit nahi
        else:
            status = "error"
        records.append({
            "slot_start_pkt": slot, "status": status,
            "started_at_pkt": row.get("started_at_pkt"),
            "finished_at_pkt": row.get("finished_at_pkt"),
            # log mein coin/candle waqt nahi: per-coin ok daawa nahi
            "per_coin_status": "unknown",
            "per_coin_reason": "coin_candle_time_not_in_log",
            "recorded_at": recorded_at, "source": source,
            "counts_toward_24h": source == "timer",
            "health": "incomplete", "paper_only": True})
    return records



def danger_status(danger):
    """Claude 2027-01-01 19:09: cohort ok danger sweep ka saboot nahi.

    Danger ledger alag parho; coin/candle waqt na ho to per-coin unknown
    aur health incomplete, ok ka jhoota daawa nahi.
    """
    last = (danger or {}).get("last_scan") or {}
    if not last.get("at_pkt"):
        return {"danger_status": "unknown", "per_coin_status": "unknown",
                "health": "incomplete", "paper_only": True}
    return {"danger_status": "scan_recorded",
            "danger_last_scan_at_pkt": last.get("at_pkt"),
            "danger_timeframe_minutes": last.get("timeframe_minutes"),
            "per_coin_status": "unknown",
            "per_coin_reason": "coin_candle_time_not_in_danger_ledger",
            "health": "incomplete", "paper_only": True}


def append_new(ledger_path, records):
    """Sirf naye slot likho; maujooda slot dobara nahi (duplicate rok)."""
    seen = set()
    try:
        with open(ledger_path) as fh:
            for line in fh:
                if line.strip():
                    seen.add(json.loads(line)["slot_start_pkt"])
    except FileNotFoundError:
        pass
    new = [r for r in records if r["slot_start_pkt"] not in seen]
    with open(ledger_path, "a") as fh:
        for rec in new:
            fh.write(json.dumps(rec) + "\n")
    return new


def parse_cli(argv):
    """--source timer lazmi taake timer record manual se alag gina jaye."""
    source = "manual"
    args = []
    it = iter(argv)
    for arg in it:
        if arg == "--source":
            source = next(it)
        elif arg.startswith("--source="):
            source = arg.split("=", 1)[1]
        else:
            args.append(arg)
    if source not in ("manual", "timer"):
        raise ValueError("source sirf manual ya timer")
    return args[0], args[1], args[2:], source


if __name__ == "__main__":
    import sys
    log_path, ledger_path, slots, source = parse_cli(sys.argv[1:])
    try:
        with open(log_path) as fh:
            rows = [json.loads(l) for l in fh if l.strip()]
        written = append_new(ledger_path, observe(rows, slots, source=source))
        print(json.dumps({"written": len(written), "paper_only": True}))
    except Exception as exc:  # observer fail ho to scan par asar nahi
        print(json.dumps({"written": 0, "observer_error": str(exc),
                          "paper_only": True}))
