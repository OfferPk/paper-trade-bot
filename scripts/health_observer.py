"""Claude CFO 2027-01-01 17:11 QAIDON KE ANDAR: cli.py chhue baghair observer.

Scan ke maujooda log (continuous-scan.jsonl) ko sirf parhta hai, scanner
dobara nahi chalata, signal/entry function nahi bulata, apni alag ledger
likhta hai. Status ok/missed_scan/error/unknown; output se sabit na ho
to ok nahi. Per-coin candle waqt log mein nahi, is liye per-coin status
unknown rehta hai (jhoota ok nahi). Paper only, qaida nahi badalta.
"""
import json


def observe(rows, expected_slots):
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
                            "backfilled_into_count": False, "paper_only": True})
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
            "paper_only": True})
    return records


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


if __name__ == "__main__":
    import sys
    log_path, ledger_path = sys.argv[1], sys.argv[2]
    slots = sys.argv[3:]
    try:
        with open(log_path) as fh:
            rows = [json.loads(l) for l in fh if l.strip()]
        written = append_new(ledger_path, observe(rows, slots))
        print(json.dumps({"written": len(written), "paper_only": True}))
    except Exception as exc:  # observer fail ho to scan par asar nahi
        print(json.dumps({"written": 0, "observer_error": str(exc),
                          "paper_only": True}))
