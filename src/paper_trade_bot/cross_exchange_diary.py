"""Cross-exchange tasdeeq fail diary — sirf report, qaida nahi.

Chief hukm 2027-01-01 10:19 PKT (10:01 hourly idea, sirf Bot):
har signal par mexc/binance/okx tasdeeq pass/fail aur qeemat
farq log mein rakho.

Core: asal cross_exchange_check natija event log mein — primary
(mexc) qeemat, confirm exchange, confirm qeemat, spread %,
hadd, pass/fail, reason_code aur har confirm koshish
(binance/okx) ka alag natija.

Enhancements:
1. Is ghantay, aaj, pichlay 24 ghantay aur kul pass/fail.
2. Exchange-wise koshish/pass/fail/na-azmaya ginti + wajah category.
3. Spread ausat/median/p95/sab se zyada aur hadd ke qareeb ginti.
4. Coin/direction/timeframe wise fail + top fail coin.
5. Dedupe key, atomic dashboard snapshot, kharab satar skip,
   90 din retention, sample label; fail ho to scan nahi rukta.

Koi gate, 0.5% hadd, volume, 120-second hadd, entry, exit,
sizing ya risk qaida nahi badalta. Sirf farzi paisa; asal
paisa/login/order ka koi rasta yahan nahi. Purani adhoori log
sataron se tareekhi ginti ka andaza nahi banaya jata.
"""
from __future__ import annotations

import hashlib
import json
import os
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

PKT = timezone(timedelta(hours=5))
REPO_ROOT = Path(__file__).resolve().parents[2]
RETENTION_DAYS = 90
MIN_SAMPLE = 20
EXCHANGES = ("mexc", "binance", "okx")


def events_path() -> Path:
    override = os.environ.get("PAPER_CROSS_EXCHANGE_DIARY_EVENTS")
    if override:
        return Path(override)
    return REPO_ROOT / "data" / "cross_exchange_diary_events.jsonl"


def snapshot_path() -> Path:
    override = os.environ.get("PAPER_CROSS_EXCHANGE_DIARY_SNAPSHOT")
    if override:
        return Path(override)
    return (REPO_ROOT / "docs" / "library"
            / "cross-exchange-diary.json")


def _parse(value) -> datetime | None:
    if isinstance(value, datetime):
        parsed = value
    elif value:
        try:
            parsed = datetime.fromisoformat(
                str(value).replace("Z", "+00:00"))
        except ValueError:
            return None
    else:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=PKT)
    return parsed.astimezone(PKT)


def _float(value):
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def build_event(check: dict, direction=None, timeframe_minutes=5,
                source="scalp_5m", candle_open_time_ms=None,
                now: datetime | None = None) -> dict | None:
    if not isinstance(check, dict):
        return None
    symbol = str(check.get("symbol") or "").strip().upper()
    primary = _float(check.get("primary_price"))
    if not symbol or primary is None or primary <= 0:
        return None
    at = (now or datetime.now(PKT)).astimezone(PKT)
    direction = str(direction or "").lower()
    if direction not in ("long", "short"):
        direction = "maloom_nahi"
    attempts = []
    for row in check.get("attempts") or []:
        if not isinstance(row, dict):
            continue
        name = str(row.get("exchange") or "").lower()
        if name not in EXCHANGES:
            continue
        attempts.append({
            "exchange": name,
            "halat": ("pass" if row.get("passed") else "fail"),
            "price": _float(row.get("price")),
            "spread_pct": _float(row.get("spread_pct")),
            "reason_code": str(row.get("reason_code") or ""),
            "reason": str(row.get("reason") or "")[:240],
        })
    confirm_source = str(check.get("confirm_source") or "").lower()
    if not attempts and confirm_source in EXCHANGES:
        # Purana check record: sirf jo darj hai wahi, andaza nahi.
        attempts.append({
            "exchange": confirm_source,
            "halat": "pass" if check.get("passed") else "fail",
            "price": _float(check.get("confirm_price")),
            "spread_pct": _float(check.get("spread_pct")),
            "reason_code": str(check.get("reason_code") or ""),
            "reason": str(check.get("reason") or "")[:240],
        })
    raw_key = "|".join(str(x) for x in (
        source, symbol, direction, timeframe_minutes,
        candle_open_time_ms or at.replace(second=0, microsecond=0),
        primary, confirm_source, check.get("confirm_price"),
        check.get("spread_pct"), check.get("reason_code")))
    return {
        "dedupe_key": hashlib.sha256(
            raw_key.encode("utf-8")).hexdigest()[:24],
        "at_pkt": at.isoformat(),
        "hour_pkt": at.replace(minute=0, second=0,
                               microsecond=0).isoformat(),
        "source": str(source),
        "symbol": symbol,
        "direction": direction,
        "timeframe_minutes": timeframe_minutes,
        "candle_open_time_ms": candle_open_time_ms,
        "primary_exchange": "mexc",
        "primary_price": primary,
        "confirm_exchange": confirm_source or None,
        "confirm_price": _float(check.get("confirm_price")),
        "spread_pct": _float(check.get("spread_pct")),
        "max_spread_pct": _float(check.get("max_spread_pct")),
        "passed": bool(check.get("passed")),
        "halat": "pass" if check.get("passed") else "fail",
        "reason_code": str(check.get("reason_code") or "maloom_nahi"),
        "reason": str(check.get("reason") or "")[:320],
        "attempts": attempts,
        "paper_only": True,
    }


def record(check: dict, **kwargs) -> dict | None:
    """Event darj karo; duplicate/fail par scan kabhi nahi rukta."""
    if os.environ.get("PAPER_CROSS_EXCHANGE_DIARY_OFF"):
        return None
    try:
        target = (Path(kwargs.pop("path")) if "path" in kwargs
                  else events_path())
        event = build_event(check, **kwargs)
        if event is None:
            return None
        existing = {row.get("dedupe_key")
                    for row in read_events(target)}
        if event["dedupe_key"] in existing:
            return None
        target.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps(event, ensure_ascii=False) + "\n"
        fd = os.open(target,
                     os.O_APPEND | os.O_CREAT | os.O_WRONLY, 0o644)
        try:
            os.write(fd, line.encode("utf-8"))
        finally:
            os.close(fd)
        return event
    except Exception:
        return None


def read_events(path: Path | None = None) -> list[dict]:
    target = Path(path) if path else events_path()
    events, seen = [], set()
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
            continue
        if not isinstance(row, dict) or _parse(row.get("at_pkt")) is None:
            continue
        key = row.get("dedupe_key")
        if key and key in seen:
            continue
        if key:
            seen.add(key)
        events.append(row)
    return sorted(events, key=lambda row: row["at_pkt"])


def _percentile(values, pct):
    if not values:
        return None
    ordered = sorted(values)
    idx = min(len(ordered) - 1,
              max(0, int(round(pct * len(ordered))) - 1))
    return round(ordered[idx], 4)


def _stats(rows: list[dict]) -> dict:
    spreads = [float(r["spread_pct"]) for r in rows
               if isinstance(r.get("spread_pct"), (int, float))]
    passed = sum(1 for r in rows if r.get("passed"))
    failed = len(rows) - passed
    reasons = Counter(str(r.get("reason_code") or "maloom_nahi")
                      for r in rows)
    near = 0
    for row in rows:
        spread, limit = _float(row.get("spread_pct")), _float(
            row.get("max_spread_pct"))
        if spread is not None and limit and spread >= limit * 0.8:
            near += 1
    if not rows:
        label = "data_nahi"
    elif len(rows) < MIN_SAMPLE:
        label = "kam_sample"
    elif failed / len(rows) >= 0.5:
        label = "fail_zyada_ishara"
    else:
        label = "tasdeeq_behtar_ishara"
    return {
        "kul_signal": len(rows),
        "pass": passed,
        "fail": failed,
        "pass_pct": (round(passed / len(rows) * 100, 1)
                     if rows else None),
        "fail_pct": (round(failed / len(rows) * 100, 1)
                     if rows else None),
        "spread_walay": len(spreads),
        "ausat_spread_pct": (round(sum(spreads) / len(spreads), 4)
                             if spreads else None),
        "median_spread_pct": _percentile(spreads, 0.50),
        "p95_spread_pct": _percentile(spreads, 0.95),
        "sab_se_zyada_spread_pct": (round(max(spreads), 4)
                                    if spreads else None),
        "hadd_ke_qareeb_80pct": near,
        "wajah_wise": dict(reasons),
        "label": label,
    }


def _exchange_stats(rows: list[dict]) -> dict:
    result = {}
    for name in EXCHANGES:
        if name == "mexc":
            # Primary qeemat har event mein maujood hai.
            result[name] = {
                "koshish": len(rows), "pass": len(rows), "fail": 0,
                "na_azmaya": 0,
                "pass_pct": 100.0 if rows else None,
                "role": "primary",
            }
            continue
        attempts = [a for r in rows for a in (r.get("attempts") or [])
                    if a.get("exchange") == name]
        passed = sum(1 for a in attempts if a.get("halat") == "pass")
        result[name] = {
            "koshish": len(attempts),
            "pass": passed,
            "fail": len(attempts) - passed,
            "na_azmaya": len(rows) - len(attempts),
            "pass_pct": (round(passed / len(attempts) * 100, 1)
                         if attempts else None),
            "role": "confirm",
            "wajah_wise": dict(Counter(
                str(a.get("reason_code") or "maloom_nahi")
                for a in attempts)),
        }
    return result


def _group(rows, values):
    groups = defaultdict(list)
    for row, value in zip(rows, values):
        groups[str(value if value is not None else "maloom_nahi")].append(row)
    return {key: _stats(groups[key]) for key in sorted(groups)}


def build_diary(rows: list[dict] | None = None,
                now: datetime | None = None,
                root: Path | None = None) -> dict:
    if rows is None:
        path = (Path(root) / "data"
                / "cross_exchange_diary_events.jsonl") if root else None
        rows = read_events(path)
    at = (now or datetime.now(PKT)).astimezone(PKT)
    cutoff = at - timedelta(days=RETENTION_DAYS)
    rows = [r for r in rows if _parse(r.get("at_pkt"))
            and _parse(r["at_pkt"]) >= cutoff]
    hour_start = at.replace(minute=0, second=0, microsecond=0)
    day_start = at.replace(hour=0, minute=0, second=0, microsecond=0)

    def since(start):
        return [r for r in rows if _parse(r["at_pkt"]) >= start]

    hourly = {}
    for offset in range(47, -1, -1):
        start = hour_start - timedelta(hours=offset)
        hourly[start.isoformat()] = _stats([
            r for r in rows
            if start <= _parse(r["at_pkt"]) < start + timedelta(hours=1)])
    fail_coins = Counter(r["symbol"] for r in rows if not r.get("passed"))
    kul = _stats(rows)
    return {
        "paper_only": True,
        "warning": "Sirf report hai, trade qaida nahi badalta. "
                   "Sirf farzi paisa.",
        "updated_at_pkt": at.isoformat(),
        "current_hour_pkt": hour_start.isoformat(),
        "is_ghantay": _stats(since(hour_start)),
        "aaj": _stats(since(day_start)),
        "pichlay_24_ghantay": _stats(since(at - timedelta(hours=24))),
        "kul": kul,
        "ghanta_wise_pichlay_48": hourly,
        "exchange_wise": _exchange_stats(rows),
        "coin_wise": _group(rows, [r.get("symbol") for r in rows]),
        "direction_wise": _group(rows, [r.get("direction") for r in rows]),
        "timeframe_wise": _group(
            rows, [r.get("timeframe_minutes") for r in rows]),
        "top_fail_coin": [{"symbol": s, "fail": c}
                          for s, c in fail_coins.most_common(10)],
        "aakhri_signal": rows[-10:][::-1],
        "saboot_halat": ("tasdeeq_ishara" if len(rows) >= MIN_SAMPLE
                         else "abhi_sample_kam_saboot_nahi"),
        "saboot_note": (
            f"Tasdeeq pattern ka ishara kam az kam {MIN_SAMPLE} "
            "signal par hai; coin/source farq parkhay baghair "
            "0.5% hadd ya qaida nahi badalna. Diary lagne se pehle "
            "ki adhoori log satron se andaza nahi banaya gaya."),
        "data_quality": {
            "unique_event": len(rows),
            "retention_din": RETENTION_DAYS,
        },
    }


def write_snapshot(now: datetime | None = None,
                   root: Path | None = None) -> dict:
    diary = build_diary(now=now, root=root)
    target = snapshot_path()
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_name(f".{target.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(diary, ensure_ascii=False, indent=1)
                       + "\n", encoding="utf-8")
        os.replace(tmp, target)
    except OSError:
        pass
    return diary


def _line(label, stats):
    return (f"  {label}: kul {stats['kul_signal']} pass "
            f"{stats['pass']} fail {stats['fail']} pass% "
            f"{stats['pass_pct']} ausat spread "
            f"{stats['ausat_spread_pct']}% p95 "
            f"{stats['p95_spread_pct']}% sab se zyada "
            f"{stats['sab_se_zyada_spread_pct']}% "
            f"({stats['label']})")


def report_lines(diary: dict | None = None) -> list[str]:
    diary = diary or build_diary()
    lines = [
        "Cross-exchange tasdeeq fail diary (mexc/binance/okx, "
        "sirf report, qaida nahi badalta):",
        _line("is ghantay", diary["is_ghantay"]),
        _line("aaj", diary["aaj"]),
        _line("pichlay 24 ghantay", diary["pichlay_24_ghantay"]),
        _line("kul", diary["kul"]),
    ]
    for name in EXCHANGES:
        item = diary["exchange_wise"][name]
        lines.append(
            f"  {name}: koshish {item['koshish']} pass "
            f"{item['pass']} fail {item['fail']} na-azmaya "
            f"{item['na_azmaya']} pass% {item['pass_pct']}")
    if diary["top_fail_coin"]:
        lines.append("  top fail coin: " + ", ".join(
            f"{x['symbol']} {x['fail']}"
            for x in diary["top_fail_coin"][:5]))
    lines.append(f"  {diary['saboot_halat']}; "
                 f"{diary['saboot_note']}")
    return lines
