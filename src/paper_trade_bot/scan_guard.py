"""Shared execute lock + scan-slot idempotency.

Chief hukm 2026-12-31: lagatar scan Muse ke andar chale, scheduled
agent runs par na rukay. Service aur scheduled scan agar ek hi waqt
aa jayen to duplicate paper trade nahi khulna chahiye.

Is liye har ``--execute`` command ek hi file lock leta hai. Scalp
(5 minute), cohort (30 minute) aur dream (60 minute) scan apna
candle slot pehle claim karte hain; wohi slot dobara aaye to scan
skip hota hai, ledger dobara nahi badalti. Gates, risk aur paper-only
qaiday is file se nahi badaltay.
"""
from __future__ import annotations

import fcntl
import json
import os
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterator

PKT = timezone(timedelta(hours=5))
SLOT_MINUTES = {
    "scalp-scan": 5,
    "cohort-scan": 30,
    "dream-scan": 60,
}
LOCK_FILENAME = ".scan-execute.lock"
SLOTS_FILENAME = "scan_slots.json"


class ScanGuardError(RuntimeError):
    """Scan is liye nahi chala ke lock/slot pehle se liya hua hai."""


class ScanAlreadyRunning(ScanGuardError):
    pass


class DuplicateScanSlot(ScanGuardError):
    pass


def slot_start(command: str, now: datetime) -> datetime | None:
    """Command ke candle slot ki shuruaat (PKT), ya None."""
    minutes = SLOT_MINUTES.get(command)
    if minutes is None:
        return None
    local = now.astimezone(PKT)
    floored = (local.minute // minutes) * minutes
    return local.replace(minute=floored, second=0, microsecond=0)


def slot_key(command: str, now: datetime) -> str | None:
    start = slot_start(command, now)
    if start is None:
        return None
    return f"{command}:{start.isoformat()}"


def _atomic_write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=1, sort_keys=True)
        fh.write("\n")
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)
    try:
        dir_fd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)
    except OSError:
        pass


def _load_slots(path: Path) -> dict:
    if not path.exists():
        return {"paper_only": True, "slots": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        # Kharab slot file par andaza nahi: scan rok do taake duplicate
        # trade ka risk na ho.
        raise ScanGuardError(f"scan slot file parhi nahi gayi: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("slots"), dict):
        raise ScanGuardError("scan slot file ki shakal durust nahi")
    return data


def _prune(slots: dict, now: datetime) -> None:
    cutoff = now.astimezone(PKT) - timedelta(days=3)
    for key in list(slots):
        try:
            stamp = datetime.fromisoformat(str(slots[key].get("slot_start_pkt")))
        except (AttributeError, TypeError, ValueError):
            continue
        if stamp < cutoff:
            del slots[key]


@contextmanager
def execute_guard(command: str, repo_root: Path,
                  now: datetime | None = None) -> Iterator[str | None]:
    """Ek execute command ke liye global lock + slot claim.

    Lock poori command ke doran rehta hai. Slot command shuru honay
    se pehle claim hota hai; process beech mein mar jaye to wohi slot
    dobara nahi chalega (duplicate se bachna missed scan se behtar
    hai), agla slot aam tartib se chalega.
    """
    moment = now or datetime.now(PKT)
    data_dir = Path(repo_root) / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    lock_path = data_dir / LOCK_FILENAME
    slots_path = data_dir / SLOTS_FILENAME
    key = slot_key(command, moment)
    start = slot_start(command, moment)

    with lock_path.open("a+", encoding="utf-8") as lock_fh:
        try:
            fcntl.flock(lock_fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ScanAlreadyRunning(
                "doosra paper scan pehle se chal raha hai; "
                "duplicate rokne ke liye ye scan skip") from exc
        try:
            if key is not None and start is not None:
                state = _load_slots(slots_path)
                slots = state["slots"]
                _prune(slots, moment)
                if key in slots:
                    raise DuplicateScanSlot(
                        f"ye scan slot pehle claim ho chuka hai: {key}; "
                        "duplicate trade rokne ke liye skip")
                slots[key] = {
                    "command": command,
                    "slot_start_pkt": start.isoformat(),
                    "claimed_at_pkt": moment.astimezone(PKT).isoformat(),
                    "pid": os.getpid(),
                    "status": "claimed",
                    "paper_only": True,
                }
                state["updated_at_pkt"] = moment.astimezone(PKT).isoformat()
                _atomic_write_json(slots_path, state)
            try:
                yield key
            except BaseException:
                if key is not None:
                    state = _load_slots(slots_path)
                    row = state["slots"].get(key)
                    if isinstance(row, dict):
                        row["status"] = "failed"
                        row["finished_at_pkt"] = datetime.now(PKT).isoformat()
                        state["updated_at_pkt"] = row["finished_at_pkt"]
                        _atomic_write_json(slots_path, state)
                raise
            else:
                if key is not None:
                    state = _load_slots(slots_path)
                    row = state["slots"].get(key)
                    if isinstance(row, dict):
                        row["status"] = "completed"
                        row["finished_at_pkt"] = datetime.now(PKT).isoformat()
                        state["updated_at_pkt"] = row["finished_at_pkt"]
                        _atomic_write_json(slots_path, state)
        finally:
            fcntl.flock(lock_fh.fileno(), fcntl.LOCK_UN)
