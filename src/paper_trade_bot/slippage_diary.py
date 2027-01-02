"""Slippage diary — sirf report, trade qaida nahi.

Chief faisla 2026-12-31 19:30 PKT: har shadow signal par
candle-close qeemat aur live entry qeemat ka farq log ho, taake
pata chale dair se entry kitna edge kha rahi hai.

Ye module koi gate, volume, 120-second hadd, entry, exit ya
sizing nahi badalta. Recording best-effort hai: diary fail ho
jaye to lagatar scan kabhi nahi rukta. Sirf farzi paisa; asal
paisa/login/order ka koi rasta yahan nahi.

Core record: source, symbol, direction, timeframe, candle close,
live price, signed/adverse farq % aur bps, signal age.
Enhancements:
1. Adverse/favourable alag pehchan (long mehnga = adverse,
   short sasta = adverse).
2. Stop distance mile to edge khaya hua R mein.
3. Delay bucket: on_time <=120s, delayed >120s (sirf label,
   hadd nahi badalti).
4. Source/timeframe/direction wise ginti + ausat/median/p95.
5. Dedupe key, atomic dashboard snapshot, kharab satar skip,
   30 din retention, recording fail par scan mehfooz.
6. Exit trigger-vs-live phislan isi diary mein (Gemini HAAN
   2027-01-02 19:01): stop/target/time-exit trigger ke saath
   usi scan mein pehle se aayi live ticker qeemat, extra API
   call nahi. Stop overshoot aur target overshoot alag; target
   ke oopar favourable harkat munafa nahi gini jati, sirf
   shadow farq hai. Live na mile to missing alag, andaza nahi.
"""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

PKT = timezone(timedelta(hours=5))
REPO_ROOT = Path(__file__).resolve().parents[2]
RETENTION_DAYS = 30
ON_TIME_SECONDS = 120.0


def events_path() -> Path:
    override = os.environ.get("PAPER_SLIPPAGE_DIARY_EVENTS")
    if override:
        return Path(override)
    return REPO_ROOT / "data" / "slippage_diary_events.jsonl"


def snapshot_path() -> Path:
    override = os.environ.get("PAPER_SLIPPAGE_DIARY_SNAPSHOT")
    if override:
        return Path(override)
    return REPO_ROOT / "docs" / "library" / "slippage-diary.json"


def _parse(value) -> datetime | None:
    if isinstance(value, datetime):
        return value.astimezone(PKT)
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=PKT)
    return parsed.astimezone(PKT)


def _dedupe_key(source, symbol, direction, timeframe, candle_close_at,
                candle_close, live_price) -> str:
    raw = "|".join(str(x) for x in (
        source, symbol, direction, timeframe, candle_close_at,
        candle_close, live_price))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]


def build_event(source: str, symbol: str, direction: str,
                timeframe_minutes, candle_close, live_price,
                candle_close_at=None, live_at=None,
                stop_distance=None, live_source=None,
                detail: str = "", now: datetime | None = None) -> dict | None:
    """Ek diary event banao; qeemat kharab ho to None (andaza nahi)."""
    try:
        close = float(candle_close)
        live = float(live_price)
    except (TypeError, ValueError):
        return None
    if close <= 0 or live <= 0:
        return None
    direction = str(direction or "long").lower()
    if direction not in ("long", "short"):
        direction = "long"
    sign = 1.0 if direction == "long" else -1.0
    signed_pct = (live / close - 1.0) * 100.0
    # Adverse: long ko mehnga mila ya short ko sasta mila.
    adverse_pct = sign * signed_pct
    at = (now or datetime.now(PKT)).astimezone(PKT)
    close_at = _parse(candle_close_at)
    live_dt = _parse(live_at) or at
    age = None
    if close_at is not None:
        age = round((live_dt - close_at).total_seconds(), 1)
    edge_r = None
    try:
        stop_dist = float(stop_distance) if stop_distance else None
    except (TypeError, ValueError):
        stop_dist = None
    if stop_dist and stop_dist > 0:
        edge_r = round(sign * (live - close) / stop_dist, 6)
    return {
        "kind": "entry",
        "dedupe_key": _dedupe_key(
            source, symbol, direction, timeframe_minutes,
            close_at.isoformat() if close_at else "",
            close, live),
        "at_pkt": at.isoformat(),
        "hour_pkt": at.strftime("%Y-%m-%dT%H:00"),
        "source": str(source),
        "symbol": str(symbol),
        "direction": direction,
        "timeframe_minutes": timeframe_minutes,
        "candle_close": close,
        "candle_close_at_pkt": close_at.isoformat() if close_at else None,
        "live_price": live,
        "live_at_pkt": live_dt.isoformat(),
        "live_source": live_source,
        "farq_pct": round(signed_pct, 6),
        "farq_bps": round(signed_pct * 100.0, 2),
        "adverse_pct": round(adverse_pct, 6),
        "adverse_bps": round(adverse_pct * 100.0, 2),
        "halat": ("adverse" if adverse_pct > 0 else
                  "favourable" if adverse_pct < 0 else "barabar"),
        "signal_age_seconds": age,
        "delay_bucket": (None if age is None else
                         "on_time" if age <= ON_TIME_SECONDS else "delayed"),
        "edge_khaya_r": edge_r,
        "detail": str(detail)[:160],
        "paper_only": True,
    }


def record(source: str, symbol: str, direction: str, timeframe_minutes,
           candle_close, live_price, **kwargs) -> dict | None:
    """Event darj karo. Duplicate/fail par khamoshi — scan nahi rukta."""
    if os.environ.get("PAPER_SLIPPAGE_DIARY_OFF"):
        return None
    try:
        target = Path(kwargs.pop("path")) if "path" in kwargs else events_path()
        event = build_event(source, symbol, direction, timeframe_minutes,
                            candle_close, live_price, **kwargs)
        if event is None:
            return None
        existing = {row.get("dedupe_key") for row in read_events(target)}
        if event["dedupe_key"] in existing:
            return None
        target.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps(event, ensure_ascii=False) + "\n"
        fd = os.open(target, os.O_APPEND | os.O_CREAT | os.O_WRONLY, 0o644)
        try:
            os.write(fd, line.encode("utf-8"))
        finally:
            os.close(fd)
        return event
    except Exception:
        return None


def _num(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if number == number else None


def _exit_reason_group(reason) -> str:
    text = str(reason or "maloom_nahi").lower()
    if "liquidation" in text:
        return "liquidation"
    if "stop" in text and "time" not in text:
        return "stop"
    if "target" in text:
        return "target"
    if "time" in text:
        return "time_exit"
    return text or "maloom_nahi"


def build_exit_event(source: str, closed: dict, live=None,
                     now: datetime | None = None) -> dict | None:
    """Exit trigger vs usi scan ki live qeemat; extra call nahi.

    ``live`` mojooda scan mein pehle se fetch ki hui ticker dict
    hai. Na mile to event phir bhi banta hai magar live_status
    missing rehta hai — purani/close qeemat live keh kar nahi
    likhi jati. Asal band pnl kabhi nahi badalta.
    """
    if not isinstance(closed, dict):
        return None
    trigger = _num(closed.get("exit"))
    symbol = closed.get("symbol")
    if not symbol or trigger is None or trigger <= 0:
        return None
    direction = str(closed.get("direction") or "long").lower()
    if direction not in ("long", "short"):
        direction = "long"
    sign = 1.0 if direction == "long" else -1.0
    reason = str(closed.get("exit_reason") or "maloom_nahi")
    group = _exit_reason_group(reason)
    at = (now or datetime.now(PKT)).astimezone(PKT)
    live_price = live_at = live_source = None
    if isinstance(live, dict):
        live_price = _num(live.get("price"))
        live_at = _parse(live.get("fetched_at_pkt"))
        live_source = live.get("source")
    elif live is not None:
        live_price = _num(live)
    if live_price is not None and live_price <= 0:
        live_price = None
    signed_bps = adverse_bps = favourable_bps = None
    stop_overshoot = target_overshoot = None
    if live_price is not None:
        signed_bps = round((live_price / trigger - 1.0) * 10000.0, 2)
        # Positive adverse = trigger ke baad qeemat trade ke khilaf.
        adverse_bps = round(-sign * signed_bps, 2)
        favourable_bps = round(-adverse_bps, 2)
        if group in ("stop", "liquidation"):
            stop_overshoot = round(max(adverse_bps, 0.0), 2)
        if group == "target":
            target_overshoot = round(max(favourable_bps, 0.0), 2)
    margin = _num(closed.get("margin"))
    leverage = _num(closed.get("leverage"))
    notional = _num(closed.get("notional"))
    if notional is None and margin is not None and leverage is not None:
        notional = margin * leverage
    pnl = _num(closed.get("pnl"))
    gross = _num(closed.get("gross_pnl"))
    costs = closed.get("costs")
    if isinstance(costs, dict):
        costs = _num(costs.get("total_cost"))
    else:
        costs = _num(costs)
    shadow_delta = hypothetical_net = None
    if adverse_bps is not None and notional is not None and pnl is not None:
        # Sirf shadow: live par band hoti to net kitna hota.
        # Target overshoot is se asal munafa nahi banta.
        shadow_delta = round(-adverse_bps / 10000.0 * notional, 6)
        hypothetical_net = round(pnl + shadow_delta, 6)
    opened_at = (closed.get("opened_at_pkt") or closed.get("opened_at")
                 or closed.get("entry_at"))
    exit_at = closed.get("exit_at") or closed.get("closed_at_pkt")
    detected_at = (closed.get("exit_detected_at")
                   or closed.get("detected_at_pkt") or at.isoformat())
    raw_key = "|".join(str(x) for x in (
        "exit", source, symbol, direction, opened_at, exit_at,
        reason, trigger))
    return {
        "kind": "exit",
        "dedupe_key": hashlib.sha256(
            raw_key.encode("utf-8")).hexdigest()[:24],
        "at_pkt": at.isoformat(),
        "hour_pkt": at.strftime("%Y-%m-%dT%H:00"),
        "source": str(source),
        "symbol": str(symbol),
        "direction": direction,
        "timeframe_minutes": closed.get("timeframe_minutes"),
        "skill": closed.get("skill") or closed.get("strategy"),
        "opened_at_pkt": opened_at,
        "exit_at_pkt": exit_at,
        "exit_detected_at_pkt": detected_at,
        "exit_reason": reason,
        "exit_reason_group": group,
        "entry": _num(closed.get("entry")),
        "stop": _num(closed.get("stop")),
        "target": _num(closed.get("target")),
        "trigger_price": trigger,
        "live_price": live_price,
        "live_at_pkt": live_at.isoformat() if live_at else None,
        "live_source": live_source,
        "live_status": ("ok" if live_price is not None else
                        "missing_no_extra_api_call"),
        "farq_bps": signed_bps,
        "adverse_bps": adverse_bps,
        "favourable_bps": favourable_bps,
        "stop_overshoot_bps": stop_overshoot,
        "target_overshoot_bps": target_overshoot,
        "target_overshoot_counted_as_profit": False,
        "halat": (None if adverse_bps is None else
                  "adverse" if adverse_bps > 0 else
                  "favourable" if adverse_bps < 0 else "barabar"),
        "outcome": closed.get("outcome"),
        "margin": margin,
        "leverage": leverage,
        "notional": notional,
        "gross_pnl": gross,
        "costs": costs,
        "net_pnl": pnl,
        "shadow_live_delta_usdt": shadow_delta,
        "hypothetical_net_if_live_usdt": hypothetical_net,
        "paper_only": True,
    }


def record_exit(source: str, closed: dict, live=None,
                now: datetime | None = None,
                path: Path | None = None) -> dict | None:
    """Exit event darj karo; duplicate/fail scan nahi rokta."""
    if os.environ.get("PAPER_SLIPPAGE_DIARY_OFF"):
        return None
    try:
        target = Path(path) if path else events_path()
        event = build_exit_event(source, closed, live=live, now=now)
        if event is None:
            return None
        existing = {row.get("dedupe_key") for row in read_events(target)}
        if event["dedupe_key"] in existing:
            return None
        target.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps(event, ensure_ascii=False) + "\n"
        fd = os.open(target, os.O_APPEND | os.O_CREAT | os.O_WRONLY, 0o644)
        try:
            os.write(fd, line.encode("utf-8"))
        finally:
            os.close(fd)
        return event
    except Exception:
        return None


def read_events(path: Path | None = None) -> list[dict]:
    target = Path(path) if path else events_path()
    events = []
    try:
        lines = target.read_text(encoding="utf-8").splitlines()
    except OSError:
        return events
    seen = set()
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(row, dict):
            continue
        key = row.get("dedupe_key")
        if key and key in seen:
            continue
        if key:
            seen.add(key)
        events.append(row)
    return events


def _percentile(values: list[float], pct: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    idx = min(len(ordered) - 1,
              max(0, int(round(pct * len(ordered))) - 1))
    return round(ordered[idx], 4)


def _stats(rows: list[dict]) -> dict:
    adverse = [float(r["adverse_bps"]) for r in rows
               if isinstance(r.get("adverse_bps"), (int, float))]
    ages = [float(r["signal_age_seconds"]) for r in rows
            if isinstance(r.get("signal_age_seconds"), (int, float))]
    edges = [float(r["edge_khaya_r"]) for r in rows
             if isinstance(r.get("edge_khaya_r"), (int, float))]
    return {
        "signal": len(rows),
        "adverse": sum(1 for r in rows if r.get("halat") == "adverse"),
        "favourable": sum(1 for r in rows if r.get("halat") == "favourable"),
        "barabar": sum(1 for r in rows if r.get("halat") == "barabar"),
        "delayed_120s_se_zyada": sum(
            1 for r in rows if r.get("delay_bucket") == "delayed"),
        "ausat_adverse_bps": (round(sum(adverse) / len(adverse), 2)
                              if adverse else None),
        "median_adverse_bps": _percentile(adverse, 0.50),
        "p95_adverse_bps": _percentile(adverse, 0.95),
        "sab_se_bura_adverse_bps": (round(max(adverse), 2)
                                    if adverse else None),
        "ausat_signal_age_seconds": (round(sum(ages) / len(ages), 1)
                                     if ages else None),
        "ausat_edge_khaya_r": (round(sum(edges) / len(edges), 6)
                               if edges else None),
        "kul_edge_khaya_r": round(sum(edges), 6) if edges else None,
    }


def _exit_stats(rows: list[dict]) -> dict:
    live_rows = [r for r in rows if r.get("live_status") == "ok"]
    adverse = [_num(r.get("adverse_bps")) for r in live_rows]
    adverse = [x for x in adverse if x is not None]
    stop_over = [_num(r.get("stop_overshoot_bps")) for r in live_rows]
    stop_over = [x for x in stop_over if x is not None]
    target_over = [_num(r.get("target_overshoot_bps"))
                   for r in live_rows]
    target_over = [x for x in target_over if x is not None]
    nets = [_num(r.get("net_pnl")) for r in rows]
    nets = [x for x in nets if x is not None]
    deltas = [_num(r.get("shadow_live_delta_usdt")) for r in live_rows]
    deltas = [x for x in deltas if x is not None]
    net = round(sum(nets), 6) if nets else None
    return {
        "exit": len(rows),
        "live_ok": len(live_rows),
        "live_missing": len(rows) - len(live_rows),
        "adverse": sum(1 for r in live_rows
                       if r.get("halat") == "adverse"),
        "favourable": sum(1 for r in live_rows
                          if r.get("halat") == "favourable"),
        "barabar": sum(1 for r in live_rows
                       if r.get("halat") == "barabar"),
        "ausat_adverse_bps": (round(sum(adverse) / len(adverse), 2)
                              if adverse else None),
        "median_adverse_bps": _percentile(adverse, 0.50),
        "p95_adverse_bps": _percentile(adverse, 0.95),
        "sab_se_bura_adverse_bps": (round(max(adverse), 2)
                                    if adverse else None),
        "ausat_stop_overshoot_bps": (
            round(sum(stop_over) / len(stop_over), 2)
            if stop_over else None),
        "sab_se_bara_stop_overshoot_bps": (
            round(max(stop_over), 2) if stop_over else None),
        "ausat_target_overshoot_bps": (
            round(sum(target_over) / len(target_over), 2)
            if target_over else None),
        "sab_se_bara_target_overshoot_bps": (
            round(max(target_over), 2) if target_over else None),
        "target_overshoot_counted_as_profit": False,
        "net_pnl_kharch_baad": net,
        "expectancy_kharch_baad": (
            round(net / len(nets), 6) if nets else None),
        "shadow_live_delta_usdt": (
            round(sum(deltas), 6) if deltas else None),
        "sample_halat": ("data_nahi" if not rows else
                         "sample_chhota_saboot_nahi"
                         if len(live_rows) < 30 else "behtar_sample"),
    }


def _exit_group(rows: list[dict], field: str) -> dict:
    groups: dict[str, list[dict]] = {}
    for row in rows:
        groups.setdefault(
            str(row.get(field) or "maloom_nahi"), []).append(row)
    return {name: _exit_stats(items)
            for name, items in sorted(groups.items())}


def _group(rows: list[dict], field: str) -> dict:
    groups: dict[str, list[dict]] = {}
    for row in rows:
        groups.setdefault(str(row.get(field) or "maloom_nahi"), []).append(row)
    return {name: _stats(items) for name, items in sorted(groups.items())}


def build_diary(events: list[dict] | None = None,
                now: datetime | None = None) -> dict:
    all_rows = read_events() if events is None else events
    rows = [r for r in all_rows if r.get("kind") != "exit"]
    exit_rows = [r for r in all_rows if r.get("kind") == "exit"]
    at = (now or datetime.now(PKT)).astimezone(PKT)
    current_hour = at.strftime("%Y-%m-%dT%H:00")
    cutoff24 = at - timedelta(hours=24)

    def _when(row):
        return _parse(row.get("at_pkt"))

    is_ghantay = [r for r in rows if str(r.get("hour_pkt")) == current_hour]
    pichlay24 = [r for r in rows
                 if _when(r) is not None and _when(r) >= cutoff24]
    return {
        "paper_only": True,
        "warning": "Sirf report hai, trade qaida nahi badalta. "
                   "Sirf farzi paisa.",
        "updated_at_pkt": at.isoformat(),
        "current_hour_pkt": current_hour,
        "is_ghantay": _stats(is_ghantay),
        "pichlay_24_ghantay": _stats(pichlay24),
        "kul": _stats(rows),
        "source_wise_24h": _group(pichlay24, "source"),
        "timeframe_wise_24h": _group(pichlay24, "timeframe_minutes"),
        "direction_wise_24h": _group(pichlay24, "direction"),
        "aakhri_signal": rows[-10:][::-1],
        "exit_phislan": {
            "kul": _exit_stats(exit_rows),
            "reason_wise": _exit_group(exit_rows, "exit_reason_group"),
            "source_wise": _exit_group(exit_rows, "source"),
            "timeframe_wise": _exit_group(
                exit_rows, "timeframe_minutes"),
            "direction_wise": _exit_group(exit_rows, "direction"),
            "aakhri_exit": exit_rows[-10:][::-1],
            "note": ("Live qeemat usi scan mein pehle se aayi "
                     "ticker hai, extra API call nahi. Target "
                     "overshoot favourable shadow hai, asal "
                     "munafa nahi gina gaya."),
        },
        "kul_events": len(all_rows),
    }


def write_snapshot(now: datetime | None = None) -> dict:
    diary = build_diary(now=now)
    target = snapshot_path()
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_name(f".{target.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(diary, ensure_ascii=False, indent=1)
                       + "\n", encoding="utf-8")
        os.replace(tmp, target)
    except OSError:
        pass
    _prune_events(now=now)
    return diary


def _prune_events(now: datetime | None = None) -> None:
    target = events_path()
    try:
        rows = read_events(target)
        if not rows:
            return
        at = (now or datetime.now(PKT)).astimezone(PKT)
        cutoff = at - timedelta(days=RETENTION_DAYS)
        kept = [r for r in rows
                if (_parse(r.get("at_pkt")) or at) >= cutoff]
        if len(kept) == len(rows):
            return
        tmp = target.with_name(f".{target.name}.{os.getpid()}.tmp")
        tmp.write_text("".join(
            json.dumps(r, ensure_ascii=False) + "\n" for r in kept),
            encoding="utf-8")
        os.replace(tmp, target)
    except OSError:
        pass


def report_lines(diary: dict | None = None) -> list[str]:
    diary = diary or build_diary()
    h = diary["is_ghantay"]
    d = diary["pichlay_24_ghantay"]
    lines = [
        f"Slippage diary (ghanta {diary['current_hour_pkt']} PKT, "
        "sirf report, qaida nahi badalta):",
        f"  is ghantay signal {h['signal']} adverse {h['adverse']} "
        f"favourable {h['favourable']} ausat adverse "
        f"{h['ausat_adverse_bps']}bps p95 {h['p95_adverse_bps']}bps "
        f"delayed {h['delayed_120s_se_zyada']}",
        f"  24h signal {d['signal']} adverse {d['adverse']} "
        f"favourable {d['favourable']} ausat adverse "
        f"{d['ausat_adverse_bps']}bps median "
        f"{d['median_adverse_bps']}bps sab se bura "
        f"{d['sab_se_bura_adverse_bps']}bps ausat age "
        f"{d['ausat_signal_age_seconds']}s edge khaya ausat "
        f"{d['ausat_edge_khaya_r']}R",
    ]
    for name, stats in diary["source_wise_24h"].items():
        lines.append(
            f"  {name}: signal {stats['signal']} adverse "
            f"{stats['adverse']} ausat {stats['ausat_adverse_bps']}bps")
    exit_diary = diary.get("exit_phislan") or {}
    ex = exit_diary.get("kul") or {}
    if ex:
        lines.append(
            f"  exit phislan: exit {ex.get('exit', 0)} live-ok "
            f"{ex.get('live_ok', 0)} missing "
            f"{ex.get('live_missing', 0)} adverse "
            f"{ex.get('adverse', 0)} ausat adverse "
            f"{ex.get('ausat_adverse_bps')}bps p95 "
            f"{ex.get('p95_adverse_bps')}bps net kharch baad "
            f"{ex.get('net_pnl_kharch_baad')} expectancy "
            f"{ex.get('expectancy_kharch_baad')} "
            f"({ex.get('sample_halat')})")
        for name, stats in (exit_diary.get("reason_wise") or {}).items():
            lines.append(
                f"    {name}: exit {stats['exit']} live-ok "
                f"{stats['live_ok']} adverse {stats['adverse']} "
                f"ausat adverse {stats['ausat_adverse_bps']}bps "
                f"stop overshoot ausat "
                f"{stats['ausat_stop_overshoot_bps']}bps target "
                f"overshoot ausat "
                f"{stats['ausat_target_overshoot_bps']}bps "
                "(target overshoot munafa nahi gina) net "
                f"{stats['net_pnl_kharch_baad']}")
    return lines
