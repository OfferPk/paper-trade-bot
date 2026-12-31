"""Exchange health scoreboard — sirf jaanch/report, qaida nahi.

Chief idea 3, faisla 2026-12-31 16:08 PKT: mexc/binance/okx ke
timeout/data_fail ki ghantay-war ginti, taake scan fail ka pattern
saboot ke saath dikhe. Ye module koi gate, entry, exit ya sizing
nahi badalta; sirf har asal exchange koshish ka natija darj karta
hai. Recording fail ho jaye to scan kabhi nahi rukta (best-effort).

Events append-only JSONL mein jatay hain (ek satar = ek koshish),
scoreboard usi se banta hai: har ghanta (PKT) x har exchange —
koshish, kamyab, timeout, http_error, network, data_fail,
kamyabi %, ausat aur p95 latency, aakhri kamyabi/ghalti.
Snapshot docs/library/exchange-health.json mein likha jata hai
taake mobile dashboard wahi parhay. Sirf farzi paisa; asal
paisa/login/order ka koi rasta yahan nahi.
"""
from __future__ import annotations

import json
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

PKT = timezone(timedelta(hours=5))
REPO_ROOT = Path(__file__).resolve().parents[2]
EXCHANGES = ("mexc", "binance", "okx")
OUTCOMES = ("ok", "timeout", "http_error", "network", "data_fail")
HISTORY_HOURS = 48
EVENT_RETENTION_DAYS = 7


def events_path() -> Path:
    override = os.environ.get("PAPER_EXCHANGE_HEALTH_EVENTS")
    if override:
        return Path(override)
    return REPO_ROOT / "data" / "exchange_health_events.jsonl"


def snapshot_path() -> Path:
    override = os.environ.get("PAPER_EXCHANGE_HEALTH_SNAPSHOT")
    if override:
        return Path(override)
    return REPO_ROOT / "docs" / "library" / "exchange-health.json"


def classify_error(exc: BaseException) -> str:
    """Ghalti ko scoreboard category mein rakho (sirf label hai)."""
    import http.client
    import urllib.error
    if isinstance(exc, urllib.error.HTTPError):
        return "http_error"
    text = str(exc).lower()
    if isinstance(exc, (TimeoutError,)) or "timed out" in text \
            or "timeout" in text:
        return "timeout"
    if isinstance(exc, (urllib.error.URLError, OSError,
                        http.client.HTTPException)):
        # URLError ke andar timeout chhupa ho sakta hai.
        reason = getattr(exc, "reason", None)
        if isinstance(reason, TimeoutError) or \
                "timed out" in str(reason).lower():
            return "timeout"
        return "network"
    return "data_fail"


def record(exchange: str, operation: str, outcome: str,
           latency_ms: float | None = None, detail: str = "",
           now: datetime | None = None, path: Path | None = None) -> None:
    """Ek koshish darj karo. Fail ho to khamoshi — scan nahi rukta."""
    if os.environ.get("PAPER_EXCHANGE_HEALTH_OFF"):
        return
    try:
        exchange = str(exchange).lower()
        if exchange not in EXCHANGES:
            return
        if outcome not in OUTCOMES:
            outcome = "data_fail"
        at = (now or datetime.now(PKT)).astimezone(PKT)
        event = {
            "at_pkt": at.isoformat(),
            "hour_pkt": at.strftime("%Y-%m-%dT%H:00"),
            "exchange": exchange,
            "operation": str(operation),
            "outcome": outcome,
            "latency_ms": (round(float(latency_ms), 1)
                           if latency_ms is not None else None),
            "detail": str(detail)[:160],
            "paper_only": True,
        }
        target = Path(path) if path else events_path()
        target.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps(event, ensure_ascii=False) + "\n"
        fd = os.open(target, os.O_APPEND | os.O_CREAT | os.O_WRONLY,
                     0o644)
        try:
            os.write(fd, line.encode("utf-8"))
        finally:
            os.close(fd)
    except Exception:
        pass  # scoreboard kabhi scan nahi rokega


class _Timer:
    def __init__(self):
        self.start = time.monotonic()

    def ms(self) -> float:
        return (time.monotonic() - self.start) * 1000.0


def timer() -> _Timer:
    return _Timer()


def read_events(path: Path | None = None) -> list[dict]:
    target = Path(path) if path else events_path()
    events = []
    try:
        lines = target.read_text(encoding="utf-8").splitlines()
    except OSError:
        return events
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue  # kharab satar skip, baqi ginti barqarar
        if isinstance(row, dict) and row.get("exchange") in EXCHANGES:
            events.append(row)
    return events


def _p95(values: list[float]) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    idx = min(len(ordered) - 1,
              max(0, int(round(0.95 * len(ordered))) - 1))
    return round(ordered[idx], 1)


def _bucket(rows: list[dict]) -> dict:
    counts = {name: 0 for name in OUTCOMES}
    latencies = []
    last_ok = None
    last_error = None
    for row in rows:
        outcome = row.get("outcome")
        if outcome in counts:
            counts[outcome] += 1
        if isinstance(row.get("latency_ms"), (int, float)):
            latencies.append(float(row["latency_ms"]))
        if outcome == "ok":
            last_ok = row.get("at_pkt")
        else:
            last_error = {"at_pkt": row.get("at_pkt"),
                          "outcome": outcome,
                          "operation": row.get("operation"),
                          "detail": row.get("detail", "")}
    total = sum(counts.values())
    success_pct = round(100.0 * counts["ok"] / total, 1) if total else None
    if total == 0:
        health = "data_nahi"
    elif success_pct >= 95:
        health = "theek"
    elif success_pct >= 80:
        health = "kamzor"
    else:
        health = "kharab"
    return {
        "koshish": total,
        **counts,
        "fail": total - counts["ok"],
        "kamyabi_pct": success_pct,
        "ausat_latency_ms": (round(sum(latencies) / len(latencies), 1)
                             if latencies else None),
        "p95_latency_ms": _p95(latencies),
        "health": health,
        "aakhri_kamyabi_pkt": last_ok,
        "aakhri_ghalti": last_error,
    }


def build_scoreboard(events: list[dict] | None = None,
                     now: datetime | None = None) -> dict:
    """Ghantay-war scoreboard: is ghantay, pichlay 24 ghantay, tareekh."""
    rows = read_events() if events is None else events
    at = (now or datetime.now(PKT)).astimezone(PKT)
    current_hour = at.strftime("%Y-%m-%dT%H:00")
    cutoff24 = at - timedelta(hours=24)
    cutoff_hist = at - timedelta(hours=HISTORY_HOURS)

    def _when(row):
        try:
            return datetime.fromisoformat(str(row.get("at_pkt")))
        except ValueError:
            return None

    hourly: dict[str, dict[str, list[dict]]] = {}
    for row in rows:
        when = _when(row)
        if when is None or when < cutoff_hist:
            continue
        hour = str(row.get("hour_pkt") or
                   when.astimezone(PKT).strftime("%Y-%m-%dT%H:00"))
        hourly.setdefault(hour, {name: [] for name in EXCHANGES})
        hourly[hour][row["exchange"]].append(row)

    history = []
    for hour in sorted(hourly):
        history.append({
            "hour_pkt": hour,
            "exchanges": {name: _bucket(hourly[hour][name])
                          for name in EXCHANGES},
        })

    def _window(predicate):
        return {name: _bucket([r for r in rows
                               if r["exchange"] == name and predicate(r)])
                for name in EXCHANGES}

    return {
        "paper_only": True,
        "warning": "Sirf jaanch/report hai, trade qaida nahi badalta. "
                   "Sirf farzi paisa.",
        "updated_at_pkt": at.isoformat(),
        "current_hour_pkt": current_hour,
        "is_ghantay": _window(
            lambda r: str(r.get("hour_pkt")) == current_hour),
        "pichlay_24_ghantay": _window(
            lambda r: (_when(r) is not None and _when(r) >= cutoff24)),
        "history_ghantay_war": history,
        "kul_events": len(rows),
    }


def write_snapshot(now: datetime | None = None) -> dict:
    """Dashboard snapshot atomic likho; puranay events saaf karo."""
    board = build_scoreboard(now=now)
    target = snapshot_path()
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_name(f".{target.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(board, ensure_ascii=False, indent=1)
                       + "\n", encoding="utf-8")
        os.replace(tmp, target)
    except OSError:
        pass
    _prune_events(now=now)
    return board


def _prune_events(now: datetime | None = None) -> None:
    """7 din se puranay events hatao taake file phoolay nahi."""
    target = events_path()
    try:
        rows = read_events(target)
        if not rows:
            return
        at = (now or datetime.now(PKT)).astimezone(PKT)
        cutoff = at - timedelta(days=EVENT_RETENTION_DAYS)
        kept = []
        for row in rows:
            try:
                when = datetime.fromisoformat(str(row.get("at_pkt")))
            except ValueError:
                continue
            if when >= cutoff:
                kept.append(row)
        if len(kept) == len(rows):
            return
        tmp = target.with_name(f".{target.name}.{os.getpid()}.tmp")
        tmp.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n"
                               for r in kept), encoding="utf-8")
        os.replace(tmp, target)
    except OSError:
        pass


def report_lines(board: dict | None = None) -> list[str]:
    """Hourly report ke liye ek satar har exchange par."""
    board = board or build_scoreboard()
    lines = [f"Exchange health scoreboard (ghanta "
             f"{board['current_hour_pkt']} PKT, sirf jaanch):"]
    for name in EXCHANGES:
        b = board["is_ghantay"][name]
        d = board["pichlay_24_ghantay"][name]
        lines.append(
            f"  {name}: is ghantay koshish {b['koshish']} ok {b['ok']} "
            f"timeout {b['timeout']} http {b['http_error']} "
            f"network {b['network']} data_fail {b['data_fail']} "
            f"kamyabi {b['kamyabi_pct']}% health {b['health']} | "
            f"24h koshish {d['koshish']} fail {d['fail']} "
            f"kamyabi {d['kamyabi_pct']}%")
    return lines
