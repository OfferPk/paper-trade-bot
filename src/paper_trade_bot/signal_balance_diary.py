"""Long/short signal balance diary — sirf report, qaida nahi.

Chief hukm 2027-01-01 09:45 PKT (09:01 hourly idea): har ghantay
long aur short signal ki alag ginti log mein rakho.

Core: asal paper/shadow signal logs se unique signal events,
ghanta-war PKT long/short ginti. Wallet aur leverage ek hi scalp
candle/signal ko do jagah likhtay hain, is liye symbol+candle+
direction+timeframe par dedupe hota hai aur sources alag darj
rehtay hain. Direction darj na ho to andaza nahi, maloom_nahi.

Enhancements:
1. Is ghantay, aaj, pichlay 24 ghantay aur kul balance.
2. Source aur timeframe wise long/short breakdown.
3. Khulay signal banam rukay signal alag ginti.
4. Har direction ke top coins aur aakhri signal.
5. Imbalance/sample label, dedupe/data-quality ginti, atomic
   dashboard snapshot; fail ho to scan kabhi nahi rukta.

Koi gate, volume, 120-second hadd, entry, exit, sizing ya risk
qaida nahi badalta. Sirf farzi paisa; asal paisa/login/order ka
koi rasta yahan nahi.
"""
from __future__ import annotations

import json
import os
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

PKT = timezone(timedelta(hours=5))
REPO_ROOT = Path(__file__).resolve().parents[2]
DIRECTIONS = ("long", "short", "maloom_nahi")
MIN_BALANCE_SAMPLE = 20


def snapshot_path() -> Path:
    override = os.environ.get("PAPER_SIGNAL_BALANCE_SNAPSHOT")
    if override:
        return Path(override)
    return REPO_ROOT / "docs" / "library" / "signal-balance-diary.json"


def _read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def parse_pkt(value) -> datetime | None:
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, (int, float)):
        seconds = float(value) / 1000 if float(value) > 1e11 else float(value)
        try:
            parsed = datetime.fromtimestamp(seconds, tz=timezone.utc)
        except (OverflowError, OSError, ValueError):
            return None
    elif value:
        try:
            parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        except ValueError:
            return None
    else:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=PKT)
    return parsed.astimezone(PKT)


def _direction(value) -> str:
    value = str(value or "").lower()
    return value if value in ("long", "short") else "maloom_nahi"


def collect_signals(root: Path | None = None) -> tuple[list[dict], dict]:
    """Unique signal events; duplicate ledger satar ek event."""
    base = Path(root) if root else REPO_ROOT
    data = base / "data"
    events: dict[str, dict] = {}
    quality = {"raw_record": 0, "duplicate_chhoray": 0,
               "kharab_record": 0, "source_files": Counter()}

    def add(symbol, at, source, direction=None, timeframe=None,
            candle_ms=None, opened=None, passed=None):
        symbol = str(symbol or "").strip().upper()
        parsed = parse_pkt(at)
        if not symbol or parsed is None:
            quality["kharab_record"] += 1
            return
        quality["raw_record"] += 1
        quality["source_files"][source] += 1
        direction = _direction(direction)
        if candle_ms:
            # Wallet/leverage duplicate: direction baad mein mil sakti
            # hai, is liye pehli key direction baghair rakho.
            key = f"{symbol}:{candle_ms}:{timeframe or ''}"
        else:
            key = (f"{symbol}:{parsed.isoformat()[:16]}:"
                   f"{timeframe or ''}:{source}")
        if key in events:
            quality["duplicate_chhoray"] += 1
            event = events[key]
            if source not in event["sources"]:
                event["sources"].append(source)
            if event["direction"] == "maloom_nahi" and direction != "maloom_nahi":
                event["direction"] = direction
            if opened:
                event["opened"] = True
            if passed is not None:
                event["passed"] = bool(event.get("passed") or passed)
            return
        events[key] = {
            "symbol": symbol,
            "at_pkt": parsed.isoformat(),
            "hour_pkt": parsed.replace(minute=0, second=0,
                                       microsecond=0).isoformat(),
            "sources": [source],
            "direction": direction,
            "timeframe_minutes": timeframe,
            "opened": bool(opened),
            "passed": passed,
            "paper_only": True,
        }

    wallet = _read_json(data / "wallet_20.json")
    for row in wallet.get("signal_log") or []:
        if isinstance(row, dict):
            add(row.get("symbol"), row.get("at"), "wallet_20",
                row.get("direction"), 5, row.get("candle_open_time_ms"),
                row.get("opened"))

    leverage = _read_json(data / "leverage_experiment.json")
    for row in leverage.get("signal_log") or []:
        if isinstance(row, dict):
            add(row.get("symbol"), row.get("at"), "leverage",
                row.get("direction"), 5, row.get("candle_open_time_ms"),
                bool(row.get("opened_sleeves")), row.get("passed"))

    challenge = _read_json(data / "challenge_10_to_100.json")
    for row in challenge.get("signal_log") or []:
        if isinstance(row, dict):
            add(row.get("symbol"), row.get("at"), "challenge_10_to_100",
                "long", 60, row.get("candle_open_time_ms"))

    cohorts = _read_json(data / "cohorts.json")
    for label, ledger in (cohorts.get("cohorts") or {}).items():
        if not isinstance(ledger, dict):
            continue
        minutes = {"15m": 15, "30m": 30, "60m": 60}.get(label)
        for row in ledger.get("signal_log") or []:
            if isinstance(row, dict):
                add(row.get("symbol"), row.get("at"), f"cohort_{label}",
                    row.get("direction"),
                    row.get("timeframe_minutes", minutes),
                    opened=row.get("opened"))

    sympathy = _read_json(data / "sympathy.json")
    for scan in sympathy.get("scan_log") or []:
        if not isinstance(scan, dict):
            continue
        for decision in scan.get("decisions") or []:
            if isinstance(decision, dict):
                # Candidate direction record mein nahi; andaza nahi.
                add(decision.get("symbol"), scan.get("at"), "sympathy",
                    decision.get("direction"),
                    scan.get("timeframe_minutes"),
                    opened=decision.get("approved"))

    danger = _read_json(data / "danger_skills.json")
    danger_rows = list(danger.get("closed_trades") or [])
    if isinstance(danger.get("open_trade"), dict):
        danger_rows.append(danger["open_trade"])
    for row in danger_rows:
        if isinstance(row, dict):
            add(row.get("symbol"),
                row.get("opened_at_pkt") or row.get("entry_price_at_pkt"),
                "danger_skills", row.get("direction"),
                row.get("timeframe_minutes"), opened=True, passed=True)
    last_scan = danger.get("last_scan") or {}
    for row in last_scan.get("found") or []:
        if isinstance(row, dict):
            add(row.get("symbol"), last_scan.get("at_pkt"),
                "danger_skills", row.get("direction"),
                row.get("timeframe_minutes",
                        last_scan.get("timeframe_minutes")))

    rows = sorted(events.values(), key=lambda row: row["at_pkt"])
    quality["source_files"] = dict(quality["source_files"])
    quality["unique_event"] = len(rows)
    return rows, quality


def _stats(rows: list[dict]) -> dict:
    counts = Counter(row["direction"] for row in rows)
    long_count = counts["long"]
    short_count = counts["short"]
    known = long_count + short_count
    long_pct = round(long_count / known * 100, 1) if known else None
    if known == 0:
        label = "data_nahi"
    elif known < MIN_BALANCE_SAMPLE:
        label = "kam_sample"
    elif long_pct >= 65:
        label = "long_zyada_ishara"
    elif long_pct <= 35:
        label = "short_zyada_ishara"
    else:
        label = "mutawazan"
    return {
        "kul_signal": len(rows),
        "long": long_count,
        "short": short_count,
        "maloom_nahi": counts["maloom_nahi"],
        "long_pct": long_pct,
        "short_pct": round(short_count / known * 100, 1) if known else None,
        "farq_long_minus_short": long_count - short_count,
        "khulay_signal": sum(1 for row in rows if row["opened"]),
        "rukay_signal": sum(1 for row in rows if not row["opened"]),
        "balance_label": label,
    }


def _group(rows: list[dict], values) -> dict:
    groups: dict[str, list[dict]] = defaultdict(list)
    for row, value in zip(rows, values):
        groups[str(value if value is not None else "maloom_nahi")].append(row)
    return {key: _stats(groups[key]) for key in sorted(groups)}


def build_diary(rows: list[dict] | None = None,
                quality: dict | None = None,
                now: datetime | None = None,
                root: Path | None = None) -> dict:
    if rows is None:
        rows, collected_quality = collect_signals(root)
        quality = quality or collected_quality
    at = (now or datetime.now(PKT)).astimezone(PKT)
    hour_start = at.replace(minute=0, second=0, microsecond=0)
    day_start = at.replace(hour=0, minute=0, second=0, microsecond=0)

    def since(start):
        return [row for row in rows
                if parse_pkt(row["at_pkt"]) >= start]

    hourly = {}
    for offset in range(47, -1, -1):
        start = hour_start - timedelta(hours=offset)
        bucket = [row for row in rows
                  if start <= parse_pkt(row["at_pkt"])
                  < start + timedelta(hours=1)]
        hourly[start.isoformat()] = _stats(bucket)

    source_values = []
    source_rows = []
    for row in rows:
        for source in row["sources"]:
            source_rows.append(row)
            source_values.append(source)

    top = {}
    for direction in ("long", "short"):
        counter = Counter(row["symbol"] for row in rows
                          if row["direction"] == direction)
        top[direction] = [{"symbol": symbol, "ginti": count}
                          for symbol, count in counter.most_common(10)]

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
        "source_wise": _group(source_rows, source_values),
        "timeframe_wise": _group(
            rows, [row["timeframe_minutes"] for row in rows]),
        "top_coin_direction_wise": top,
        "aakhri_signal": rows[-10:][::-1],
        "saboot_halat": (
            "balance_ishara" if kul["long"] + kul["short"]
            >= MIN_BALANCE_SAMPLE else "abhi_sample_kam_saboot_nahi"),
        "saboot_note": (
            f"Long/short balance ka ishara kam az kam "
            f"{MIN_BALANCE_SAMPLE} maloom-direction signal par hai; "
            "source/timeframe farq parkhay baghair qaida nahi badalna. "
            "Direction darj na ho to maloom_nahi, andaza nahi."),
        "data_quality": quality or {
            "raw_record": 0, "duplicate_chhoray": 0,
            "kharab_record": 0, "source_files": {}, "unique_event": 0},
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


def _line(label: str, stats: dict) -> str:
    return (f"  {label}: kul {stats['kul_signal']} long {stats['long']} "
            f"short {stats['short']} maloom_nahi {stats['maloom_nahi']} "
            f"long% {stats['long_pct']} farq "
            f"{stats['farq_long_minus_short']:+d} khulay "
            f"{stats['khulay_signal']} rukay {stats['rukay_signal']} "
            f"({stats['balance_label']})")


def report_lines(diary: dict | None = None) -> list[str]:
    diary = diary or build_diary()
    lines = [
        "Long/short signal balance diary (ghanta-war PKT, sirf "
        "report, qaida nahi badalta):",
        _line("is ghantay", diary["is_ghantay"]),
        _line("aaj", diary["aaj"]),
        _line("pichlay 24 ghantay", diary["pichlay_24_ghantay"]),
        _line("kul", diary["kul"]),
    ]
    for direction in ("long", "short"):
        top = diary["top_coin_direction_wise"][direction][:3]
        if top:
            lines.append(
                f"  top {direction}: " + ", ".join(
                    f"{item['symbol']} {item['ginti']}" for item in top))
    quality = diary["data_quality"]
    lines.append(
        f"  duplicate chhoray {quality['duplicate_chhoray']} "
        f"kharab record {quality['kharab_record']} "
        f"unique {quality['unique_event']}; {diary['saboot_halat']}")
    return lines
