"""Candle-close se faislay tak latency capture — sirf report.

Chief/Gemini HAAN 2027-01-02 14:01 PKT: har cohort scan mein
candle close, data fetch, gate faisla aur live entry qeemat ke
exact timestamps aur is darmiyan qeemat ki harkat usi waqt log
ho, band net (kharch ke baad) ke saath. 120 second hadd aur
dair se entry expectancy kha sakti hai magar dair kis stage
mein hai ye waqt baad mein ledger se nahi nikal sakta.

Gemini shart: mojooda logging ke saath ek hi jagah, extra API
calls barhaye baghair local timestamps reuse, hard 120s line
barqarar. Is liye capture sirf cohort loop ke andar pehle se
mojood lamhon ko likhta hai — koi nayi network call nahi,
entry/gate kabhi nahi rukta, fail ho to sirf record nahi banta.

Core + 5 enhancements:
1. Stage-wise dair: scan shuru, candle fetch, live fetch,
   gate faisla — har stage alag second mein (dair kahan hai)
2. 120s hadd se faasla + breach nishan har check par
   (hadd nahi badli, sirf naap hai)
3. Candle close -> live qeemat harkat %/bps, signal simt ho
   to adverse bps alag (edge kitna khaya)
4. Dedupe (slot+symbol+timeframe+candle) — dohra record nahi
5. Band natija join (embedded/waqt match) + latency bucket
   expectancy + sample warning; band 30 se kam dawa nahi
"""
from __future__ import annotations

import json
import os
import statistics
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .sample_confidence import WARNING, confidence_label
from .six_diary_pack import REPO_ROOT, _num, _parse_time, _r, _stats

PKT = timezone(timedelta(hours=5))
HARD_LIMIT_SECONDS = 120.0
BUCKETS = (
    ("tez_60s", "Faisla 60s ke andar"),
    ("darmiyan_60_120s", "Faisla 60-120s"),
    ("der_120s_plus", "Faisla 120s se der (hadd paar)"),
    ("maloom_nahi", "Latency maloom nahi"),
)


def events_path(root=None) -> Path:
    override = os.environ.get("PAPER_LATENCY_CAPTURE_EVENTS")
    if override:
        return Path(override)
    base = Path(root) if root else REPO_ROOT
    return base / "data" / "latency_capture_events.jsonl"


def latency_bucket(decision_age_seconds):
    age = _num(decision_age_seconds)
    if age is None:
        return "maloom_nahi"
    if age <= 60.0:
        return "tez_60s"
    if age <= HARD_LIMIT_SECONDS:
        return "darmiyan_60_120s"
    return "der_120s_plus"


def _iso(value):
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.astimezone(PKT).isoformat()
    return str(value)


def _dt(value):
    if isinstance(value, datetime):
        return value.astimezone(PKT)
    return _parse_time(value)


def _gap(later, earlier):
    later, earlier = _dt(later), _dt(earlier)
    if later is None or earlier is None:
        return None
    return round((later - earlier).total_seconds(), 3)


def build_event(*, symbol, timeframe_minutes, candle_open_time_ms,
                candle_close_price, scan_started_at,
                fetch_started_at, fetch_finished_at,
                live_started_at, live_finished_at, live_price,
                live_source, gate_decided_at, direction=None,
                signal_hui=False, entry=None):
    """Ek cohort check ka latency record; koi API call nahi."""
    symbol = str(symbol).upper()
    candle_close_at = None
    if candle_open_time_ms and timeframe_minutes:
        candle_close_at = datetime.fromtimestamp(
            (int(candle_open_time_ms)
             + int(timeframe_minutes) * 60_000) / 1000, tz=PKT)
    close_price, live = _num(candle_close_price), _num(live_price)
    move_pct = move_bps = adverse_bps = None
    if close_price and live:
        move_pct = round((live - close_price) / close_price * 100, 6)
        move_bps = round(move_pct * 100, 4)
        if direction in ("long", "short"):
            # Long mein qeemat oopar gayi to entry mehngi (adverse),
            # short mein neechay gayi to adverse.
            adverse_bps = round(
                move_bps if direction == "long" else -move_bps, 4)
    decision_age = _gap(gate_decided_at, candle_close_at)
    event = {
        "kind": "latency_capture", "paper_only": True,
        "dedupe_key": "|".join(str(x) for x in (
            symbol, timeframe_minutes,
            candle_open_time_ms or _iso(scan_started_at))),
        "symbol": symbol,
        "timeframe_minutes": timeframe_minutes,
        "direction": direction, "signal_hui": bool(signal_hui),
        "entry": _num(entry),
        "candle_open_time_ms": candle_open_time_ms,
        "candle_close_at_pkt": _iso(candle_close_at),
        "candle_close_price": close_price,
        "scan_started_at_pkt": _iso(scan_started_at),
        "fetch_started_at_pkt": _iso(fetch_started_at),
        "fetch_finished_at_pkt": _iso(fetch_finished_at),
        "live_started_at_pkt": _iso(live_started_at),
        "live_finished_at_pkt": _iso(live_finished_at),
        "live_price": live, "live_source": live_source,
        "gate_decided_at_pkt": _iso(gate_decided_at),
        "stage_seconds": {
            "candle_close_se_scan_shuru": _gap(
                scan_started_at, candle_close_at),
            "candle_fetch": _gap(fetch_finished_at, fetch_started_at),
            "live_fetch": _gap(live_finished_at, live_started_at),
            "fetch_se_live": _gap(live_started_at, fetch_finished_at),
            "live_se_gate_faisla": _gap(
                gate_decided_at, live_finished_at),
            "scan_shuru_se_faisla": _gap(
                gate_decided_at, scan_started_at),
        },
        "decision_age_seconds": decision_age,
        "hard_limit_seconds": HARD_LIMIT_SECONDS,
        "hard_limit_breach": (
            decision_age is not None
            and decision_age > HARD_LIMIT_SECONDS),
        "hard_limit_bacha_seconds": (
            round(HARD_LIMIT_SECONDS - decision_age, 3)
            if decision_age is not None else None),
        "qeemat_harkat_pct": move_pct,
        "qeemat_harkat_bps": move_bps,
        "adverse_bps": adverse_bps,
        "bucket": latency_bucket(decision_age),
    }
    return event


def record_event(event, root=None):
    """Best-effort append; dedupe par dohra record nahi."""
    try:
        existing, _ = read_events(root)
        if event.get("dedupe_key") in {
                e.get("dedupe_key") for e in existing}:
            return False
        path = events_path(root)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(event, ensure_ascii=False) + "\n")
        return True
    except Exception:
        return False


def read_events(root=None):
    path = events_path(root)
    rows, kharab, seen = [], 0, set()
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return rows, kharab
    for line in lines:
        if not line.strip():
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            kharab += 1
            continue
        if not isinstance(ev, dict):
            kharab += 1
            continue
        key = ev.get("dedupe_key")
        if key and key in seen:
            continue
        if key:
            seen.add(key)
        rows.append(ev)
    rows.sort(key=lambda e: str(e.get("gate_decided_at_pkt") or ""))
    return rows, kharab


def _agg(vals):
    vals = [v for v in vals if v is not None]
    return {"ginti": len(vals),
            "ausat": _r(statistics.fmean(vals), 4) if vals else None,
            "median": _r(statistics.median(vals), 4) if vals else None,
            "p95": _r(sorted(vals)[min(len(vals) - 1,
                                       int(0.95 * len(vals)))], 4)
            if vals else None,
            "sab_zyada": _r(max(vals), 4) if vals else None,
            "sab_kam": _r(min(vals), 4) if vals else None}


def _trade_rows(closed):
    rows = []
    for t in closed:
        pnl = _num(t.get("pnl"))
        if pnl is None:
            continue
        costs_raw = t.get("costs")
        costs = _num(costs_raw.get("total_cost")) \
            if isinstance(costs_raw, dict) else _num(costs_raw)
        gross = _num(t.get("gross_pnl"))
        if gross is None:
            gross = pnl + (costs or 0.0)
        outcome = str(t.get("outcome") or "").lower()
        if outcome not in ("win", "lose", "breakeven", "liquidation"):
            outcome = "win" if pnl > 0 else "lose" if pnl < 0 \
                else "breakeven"
        rows.append({
            "raw": t, "source": t.get("_source"),
            "symbol": str(t.get("symbol") or "maloom_nahi"),
            "direction": str(t.get("direction") or "maloom_nahi"),
            "outcome": outcome, "pnl": pnl, "gross_pnl": gross,
            "costs": costs or 0.0,
            "entry": _num(t.get("entry") or t.get("entry_fill")),
            "opened_at": t.get("opened_at") or t.get("opened_at_pkt"),
        })
    return rows


def _join(rows, events):
    """Band trade ko latency se joro; purani par andaza nahi."""
    signal_events = [e for e in events if e.get("signal_hui")]
    used = set()
    for row in rows:
        embedded = row["raw"].get("latency_capture")
        if isinstance(embedded, dict) and embedded.get(
                "decision_age_seconds") is not None:
            row["latency"] = embedded
            row["join_quality"] = "embedded"
            continue
        opened = _parse_time(row["opened_at"])
        best, best_gap = None, None
        for idx, ev in enumerate(signal_events):
            if idx in used or ev.get("symbol") != row["symbol"]:
                continue
            if ev.get("direction") not in (None, row["direction"]):
                continue
            ev_entry, entry = _num(ev.get("entry")), row["entry"]
            if ev_entry and entry and abs(ev_entry - entry) / entry \
                    > 0.0005:
                continue
            at = _parse_time(ev.get("gate_decided_at_pkt"))
            if opened and at:
                gap = abs((opened - at).total_seconds())
                if gap > 900:
                    continue
            else:
                gap = 900.0
            if best_gap is None or gap < best_gap:
                best, best_gap = idx, gap
        if best is not None:
            used.add(best)
            row["latency"] = signal_events[best]
            row["join_quality"] = "waqt_entry_match"
        else:
            row["latency"] = None
            row["join_quality"] = "maloom_nahi"
    return rows


def build_report(root=None, now=None) -> dict:
    now = (now or datetime.now(PKT)).astimezone(PKT)
    events, kharab = read_events(root)
    from .ten_diary_pack import _raw_ledgers
    closed, opened = _raw_ledgers(root)
    rows = _join(_trade_rows(closed), events)
    for row in rows:
        ev = row.get("latency") or {}
        row["decision_age_seconds"] = _num(
            ev.get("decision_age_seconds"))
        row["bucket"] = (latency_bucket(row["decision_age_seconds"])
                         if ev else "maloom_nahi")
    buckets = {}
    for key, label in BUCKETS:
        sub = [r for r in rows if r["bucket"] == key]
        buckets[key] = {
            "label": label, **_stats(sub),
            "decision_age_seconds": _agg(
                [r["decision_age_seconds"] for r in sub]),
            "adverse_bps": _agg([
                _num((r.get("latency") or {}).get("adverse_bps"))
                for r in sub]),
        }
    stages = {}
    stage_keys = ("candle_close_se_scan_shuru", "candle_fetch",
                  "fetch_se_live", "live_fetch",
                  "live_se_gate_faisla", "scan_shuru_se_faisla")
    for key in stage_keys:
        stages[key] = _agg([
            _num((e.get("stage_seconds") or {}).get(key))
            for e in events])
    by_tf = defaultdict(int)
    for e in events:
        by_tf[str(e.get("timeframe_minutes"))] += 1
    joined = [r for r in rows if r["join_quality"] != "maloom_nahi"]
    signals = [e for e in events if e.get("signal_hui")]
    breaches = [e for e in events if e.get("hard_limit_breach")]
    report = {
        "paper_only": True,
        "warning": ("Sirf farzi paisa, asal paisa/login/order "
                    "kabhi nahi. Munafa zamanat nahi."),
        "chief_faisla": ("2027-01-02 14:01 PKT Gemini HAAN: "
                         "candle-close se faislay tak latency "
                         "capture, sirf report, qaida tabdeeli nahi."),
        "updated_at_pkt": now.isoformat(),
        "capture": {
            "kul_check": len(events), "signal_check": len(signals),
            "kharab_satar": kharab,
            "timeframe_wise": dict(sorted(by_tf.items())),
            "decision_age_seconds": _agg([
                _num(e.get("decision_age_seconds")) for e in events]),
            "signal_decision_age_seconds": _agg([
                _num(e.get("decision_age_seconds")) for e in signals]),
            "hard_limit_seconds": HARD_LIMIT_SECONDS,
            "hard_limit_breach": len(breaches),
            "stage_seconds": stages,
            "qeemat_harkat_bps": _agg([
                _num(e.get("qeemat_harkat_bps")) for e in events]),
            "signal_adverse_bps": _agg([
                _num(e.get("adverse_bps")) for e in signals]),
            "aakhri_check": [
                {"gate_decided_at_pkt": e.get("gate_decided_at_pkt"),
                 "symbol": e.get("symbol"),
                 "timeframe_minutes": e.get("timeframe_minutes"),
                 "signal_hui": e.get("signal_hui"),
                 "decision_age_seconds": e.get(
                     "decision_age_seconds"),
                 "hard_limit_breach": e.get("hard_limit_breach"),
                 "qeemat_harkat_bps": e.get("qeemat_harkat_bps"),
                 "adverse_bps": e.get("adverse_bps")}
                for e in events[-10:]],
        },
        "band_natija": {
            "kul_band": len(rows),
            "latency_juri_band": len(joined),
            "join_quality": {
                q: sum(r["join_quality"] == q for r in rows)
                for q in ("embedded", "waqt_entry_match",
                          "maloom_nahi")},
            "buckets": buckets,
            "halat": ("sample_chhota_saboot_nahi"
                      if len(joined) < 30 else "sample_30_plus"),
            "nishan": confidence_label(len(joined)),
            "warning": WARNING if len(joined) < 30 else None,
        },
        "khuli_trade": len(opened),
        "note": ("Latency sirf cohort loop ke local timestamps se "
                 "naapi jati hai, extra API call nahi. 120s hard "
                 "line barqarar hai, ye capture qaida nahi badalta. "
                 "Tez banam der expectancy muqabla latency-juri "
                 "band 30+ ke baad hi pakka; purani trade par "
                 "latency andaza nahi."),
    }
    report["dashboard_lines"] = report_lines(report)
    return report


def write_snapshot(now=None, root=None) -> dict:
    base = Path(root) if root else REPO_ROOT
    report = build_report(base, now=now)
    dest_dir = base / "docs" / "library"
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / "latency-capture.json"
    tmp = dest.with_name(f".{dest.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(report, ensure_ascii=False, indent=1)
                   + "\n", encoding="utf-8")
    os.replace(tmp, dest)
    return report


def _fmt(v, d=4, sign=False):
    if v is None:
        return "—"
    return f"{v:+.{d}f}" if sign else f"{v:.{d}f}"


def report_lines(report) -> list[str]:
    c = report["capture"]
    b = report["band_natija"]
    st = c["stage_seconds"]
    lines = [
        f"Latency capture: kul check {c['kul_check']} · signal "
        f"{c['signal_check']} · faisla umar ausat "
        f"{_fmt(c['decision_age_seconds']['ausat'], 1)}s median "
        f"{_fmt(c['decision_age_seconds']['median'], 1)}s p95 "
        f"{_fmt(c['decision_age_seconds']['p95'], 1)}s · 120s "
        f"breach {c['hard_limit_breach']}",
        f"Stage ausat: candle fetch "
        f"{_fmt(st['candle_fetch']['ausat'], 2)}s · live fetch "
        f"{_fmt(st['live_fetch']['ausat'], 2)}s · live se gate "
        f"{_fmt(st['live_se_gate_faisla']['ausat'], 2)}s · scan "
        f"shuru se faisla "
        f"{_fmt(st['scan_shuru_se_faisla']['ausat'], 2)}s · signal "
        f"adverse ausat {_fmt(c['signal_adverse_bps']['ausat'], 2)}bps",
        f"Band natija latency ke saath: kul band {b['kul_band']} · "
        f"latency juri {b['latency_juri_band']} ({b['nishan']}) · "
        f"{b['halat']}",
    ]
    for bucket in b["buckets"].values():
        lines.append(
            f"  {bucket['label']}: band {bucket['band_trade']} · "
            f"win {_fmt(bucket['win_pct'], 2)}% · lose "
            f"{_fmt(bucket['lose_pct'], 2)}% · net "
            f"{_fmt(bucket['net_pnl'], sign=True)} · expectancy "
            f"{_fmt(bucket['expectancy'], sign=True)} "
            f"({bucket['nishan']})")
    if b["warning"]:
        lines.append(f"⚠ {b['warning']}")
    return lines
