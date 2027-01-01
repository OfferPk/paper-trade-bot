"""RSI bucket expectancy diary — sirf report.

Chief hukm 2027-01-01 22:28 PKT (22:01 hourly idea, teeno
implement; Paper Bot wala hissa): band farzi trade ko entry waqt
ki RSI range ke hisaab se alag jeet sharah, kharch ke baad
expectancy aur net ke saath log karna, taake saboot mile ke
zyada khinchi hui qeemat par entry nuqsan deti hai ya nahi.

Core: tamam asal paper/shadow ledgers ke band trades (mirror
portfolio/daily dobara nahi) entry RSI bucket mein: <30,
30-45, 45-55, 55-70, >=70, maloom nahi. Har bucket band/win/
lose, win%/lose%, gross/kharch/net, expectancy (band ginti +
sample warning ke saath).

RSI sachai: RSI sirf record mein darj ho (trade.rsi,
signal.rsi ya indicators.rsi) to bucket banta hai. Record
mein na ho to "maloom_nahi" bucket — RSI ka andaza kabhi
nahi banaya jata, purani trade par peeche se hisaab nahi.

Enhancements:
1. Khinchi entry muqabla: direction maloom ho to long RSI>=65
   ya short RSI<=35 "khinchi", long RSI<=35 ya short RSI>=65
   "ulta_extreme", darmiyan alag; expectancy farq ke saath.
   Direction record mein na ho to ye group nahi banta.
2. Direction-wise (long/short/maloom-nahi) bucket breakdown.
3. Win banam lose entry RSI ausat/median.
4. Kharch edge-kitna-khaya (costs/|gross| %) aur gross banam
   net expectancy har bucket; bucket RSI ausat/median.
5. Source/timeframe breakdown, sample label (band 30 se kam
   warning), kharab/mirror ginti, atomic snapshot; fail ho
   to lagatar scan kabhi nahi rukta.

Koi gate, entry, exit, sizing ya risk qaida nahi badalta.
Sirf farzi paisa; asal paisa/login/order ka koi rasta nahi.
"""
from __future__ import annotations

import json
import os
import statistics
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .sample_confidence import WARNING, confidence_label

PKT = timezone(timedelta(hours=5))
REPO_ROOT = Path(__file__).resolve().parents[2]
BUCKETS = (
    ("rsi_30_se_kam", "RSI <30"),
    ("rsi_30_45", "RSI 30-45"),
    ("rsi_45_55", "RSI 45-55"),
    ("rsi_55_70", "RSI 55-70"),
    ("rsi_70_plus", "RSI >=70"),
    ("maloom_nahi", "RSI maloom nahi"),
)


def snapshot_path() -> Path:
    override = os.environ.get("PAPER_RSI_BUCKET_SNAPSHOT")
    if override:
        return Path(override)
    return REPO_ROOT / "docs" / "library" / "rsi-bucket-diary.json"


def _num(value):
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _round(value, digits=6):
    return None if value is None else round(value, digits)


def bucket_key(rsi) -> str:
    if rsi is None or rsi < 0 or rsi > 100:
        return "maloom_nahi"
    if rsi < 30:
        return "rsi_30_se_kam"
    if rsi < 45:
        return "rsi_30_45"
    if rsi < 55:
        return "rsi_45_55"
    if rsi < 70:
        return "rsi_55_70"
    return "rsi_70_plus"


def rsi_of(trade: dict):
    """Entry RSI sirf record se; na ho to None, andaza nahi."""
    containers = [trade]
    for key in ("signal", "indicators"):
        if isinstance(trade.get(key), dict):
            containers.append(trade[key])
    for box in containers:
        for key in ("rsi", "rsi_14", "entry_rsi"):
            value = _num(box.get(key))
            if value is not None and 0 <= value <= 100:
                return value
    return None


def direction_of(trade: dict) -> str:
    for box in (trade, trade.get("signal") or {}):
        if isinstance(box, dict):
            value = str(box.get("direction") or "").lower()
            if value in ("long", "short"):
                return value
    return "maloom_nahi"


def khinchi_group(rsi, direction: str) -> str:
    """Direction ke hisaab se entry kitni khinchi hui thi."""
    if rsi is None or direction not in ("long", "short"):
        return "maloom_nahi"
    if (direction == "long" and rsi >= 65) or \
            (direction == "short" and rsi <= 35):
        return "khinchi"
    if (direction == "long" and rsi <= 35) or \
            (direction == "short" and rsi >= 65):
        return "ulta_extreme"
    return "darmiyan"


def _costs(trade: dict) -> float:
    raw = trade.get("costs")
    if isinstance(raw, dict):
        value = _num(raw.get("total_cost"))
        if value is not None:
            return value
    value = _num(raw)
    if value is not None:
        return value
    return (_num(trade.get("entry_fee")) or 0.0) + \
        (_num(trade.get("exit_fee")) or 0.0)


def normalize_trade(trade, source, timeframe=None):
    if not isinstance(trade, dict):
        return None
    pnl = _num(trade.get("pnl"))
    if pnl is None:
        return None
    outcome = str(trade.get("outcome") or "").lower()
    if outcome not in ("win", "lose", "breakeven", "liquidation"):
        outcome = "win" if pnl > 0 else "lose" if pnl < 0 \
            else "breakeven"
    costs = round(_costs(trade), 6)
    gross = _num(trade.get("gross_pnl"))
    if gross is None:
        gross = pnl + costs
    rsi = rsi_of(trade)
    direction = direction_of(trade)
    tf = trade.get("timeframe_minutes", timeframe)
    if tf is None and isinstance(trade.get("signal"), dict):
        tf = trade["signal"].get("timeframe_minutes")
    return {
        "source": source,
        "symbol": str(trade.get("symbol") or "maloom_nahi"),
        "direction": direction,
        "timeframe_minutes": tf,
        "outcome": outcome,
        "pnl": round(pnl, 6),
        "gross_pnl": round(gross, 6),
        "costs": costs,
        "rsi": _round(rsi, 2),
        "bucket": bucket_key(rsi),
        "khinchi_group": khinchi_group(rsi, direction),
        "paper_only": True,
    }


def _read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def collect_trades(root: Path | None = None):
    base = Path(root) if root else REPO_ROOT
    data = base / "data"
    rows, quality = [], {"kharab_record": 0,
                         "mirror_duplicate_chhoray": 0,
                         "source_files": {}}

    def add(trades, source, timeframe=None):
        accepted = 0
        for trade in trades or []:
            row = normalize_trade(trade, source, timeframe)
            if row is None:
                quality["kharab_record"] += 1
            else:
                rows.append(row)
                accepted += 1
        quality["source_files"][source] = accepted

    add(_read_json(data / "challenge_10_to_100.json")
        .get("closed_trades"), "challenge_10_to_100", 60)
    leverage = _read_json(data / "leverage_experiment.json")
    for sleeve, ledger in (leverage.get("sleeves") or {}).items():
        if isinstance(ledger, dict):
            add(ledger.get("closed_trades"),
                f"leverage_{sleeve}", 5)
    add(_read_json(data / "wallet_20.json").get("closed_trades"),
        "wallet_20", 5)
    cohorts = _read_json(data / "cohorts.json")
    for label, ledger in (cohorts.get("cohorts") or {}).items():
        if isinstance(ledger, dict):
            add(ledger.get("closed_trades"), f"cohort_{label}",
                {"15m": 15, "30m": 30, "60m": 60}.get(label))
    add(_read_json(data / "danger_skills.json")
        .get("closed_trades"), "danger_skills")
    add(_read_json(data / "sympathy.json").get("closed_trades"),
        "sympathy")
    add(_read_json(data / "ledger.json").get("closed_trades"),
        "live_spot")
    add(_read_json(data / "paper_1000_to_10000.json")
        .get("closed_trades"), "paper_1000_to_10000")
    daily = _read_json(data / "daily_target.json")
    for day in (daily.get("days") or {}).values():
        if isinstance(day, dict):
            quality["mirror_duplicate_chhoray"] += len(
                day.get("closed_trades") or [])
    portfolio = _read_json(base / "docs" / "library"
                           / "portfolio.json")
    quality["mirror_duplicate_chhoray"] += len(
        portfolio.get("closed_trades") or [])
    return rows, quality


def _stats(rows: list[dict]) -> dict:
    band = len(rows)
    win = sum(r["outcome"] == "win" for r in rows)
    lose = sum(r["outcome"] in ("lose", "liquidation")
               for r in rows)
    net = sum(r["pnl"] for r in rows)
    gross = sum(r["gross_pnl"] for r in rows)
    costs = sum(r["costs"] for r in rows)
    rsis = [r["rsi"] for r in rows if r["rsi"] is not None]
    profit = sum(r["pnl"] for r in rows if r["pnl"] > 0)
    loss = -sum(r["pnl"] for r in rows if r["pnl"] < 0)
    return {
        "band_trade": band,
        "win": win,
        "lose": lose,
        "breakeven": band - win - lose,
        "win_pct": _round(100.0 * win / band, 2) if band else None,
        "lose_pct": _round(100.0 * lose / band, 2)
        if band else None,
        "net_pnl": _round(net),
        "gross_pnl": _round(gross),
        "costs": _round(costs),
        "expectancy": _round(net / band) if band else None,
        "gross_expectancy": _round(gross / band) if band else None,
        "kharch_har_trade": _round(costs / band) if band else None,
        "kharch_edge_hissa_pct": (
            _round(100.0 * costs / abs(gross), 2)
            if gross else None),
        "profit_factor": _round(profit / loss, 4) if loss else None,
        "rsi_ausat": _round(statistics.fmean(rsis), 2)
        if rsis else None,
        "rsi_median": _round(statistics.median(rsis), 2)
        if rsis else None,
        "rsi_record_wali": len(rsis),
        "nishan": confidence_label(band),
        "warning": WARNING if band < 30 else None,
    }


def _group_stats(rows, field, keys):
    grouped = defaultdict(list)
    for row in rows:
        grouped[str(row.get(field))].append(row)
    return {key: _stats(grouped.get(key, [])) for key in keys}


def build_report(rows=None, quality=None,
                 now: datetime | None = None) -> dict:
    now = (now or datetime.now(PKT)).astimezone(PKT)
    if rows is None:
        rows, quality = collect_trades()
    quality = quality or {"kharab_record": 0,
                          "mirror_duplicate_chhoray": 0,
                          "source_files": {}}
    by_bucket = defaultdict(list)
    for row in rows:
        by_bucket[row["bucket"]].append(row)
    buckets = {key: {"label": label, **_stats(by_bucket.get(key, []))}
               for key, label in BUCKETS}
    khinchi = _group_stats(
        rows, "khinchi_group",
        ("khinchi", "darmiyan", "ulta_extreme", "maloom_nahi"))
    kh, darm = khinchi["khinchi"], khinchi["darmiyan"]
    muqabla = {
        **khinchi,
        "expectancy_farq_khinchi_minus_darmiyan": (
            _round(kh["expectancy"] - darm["expectancy"])
            if kh["expectancy"] is not None
            and darm["expectancy"] is not None else None),
        "halat": ("sample_chhota_saboot_nahi"
                  if kh["band_trade"] < 30
                  or darm["band_trade"] < 30
                  else "parkha_ja_sakta"),
    }
    direction_wise = {}
    for direction in ("long", "short", "maloom_nahi"):
        sub = [r for r in rows if r["direction"] == direction]
        grouped = defaultdict(list)
        for row in sub:
            grouped[row["bucket"]].append(row)
        direction_wise[direction] = {
            key: _stats(grouped.get(key, [])) for key, _ in BUCKETS}
    win_rsi = [r["rsi"] for r in rows
               if r["outcome"] == "win" and r["rsi"] is not None]
    lose_rsi = [r["rsi"] for r in rows
                if r["outcome"] in ("lose", "liquidation")
                and r["rsi"] is not None]
    source_wise, tf_wise = {}, {}
    for field, target in (("source", source_wise),
                          ("timeframe_minutes", tf_wise)):
        grouped = defaultdict(list)
        for row in rows:
            grouped[str(row.get(field))].append(row)
        for name in sorted(grouped):
            sub = defaultdict(list)
            for row in grouped[name]:
                sub[row["bucket"]].append(row)
            target[name] = {key: _stats(sub.get(key, []))
                            for key, _ in BUCKETS}
    return {
        "paper_only": True,
        "warning": ("Sirf farzi paisa, asal paisa/login/order kabhi "
                    "nahi. Munafa zamanat nahi."),
        "chief_hadaf": ("Kharch ke baad musbat expectancy aur "
                        "capital munafe mein; khinchi qeemat par "
                        "entry nuqsan deti hai ya nahi, saboot se."),
        "updated_at_pkt": now.isoformat(),
        "kul": _stats(rows),
        "buckets": buckets,
        "khinchi_muqabla": muqabla,
        "direction_wise": direction_wise,
        "win_rsi": {
            "ginti": len(win_rsi),
            "ausat": _round(statistics.fmean(win_rsi), 2)
            if win_rsi else None,
            "median": _round(statistics.median(win_rsi), 2)
            if win_rsi else None},
        "lose_rsi": {
            "ginti": len(lose_rsi),
            "ausat": _round(statistics.fmean(lose_rsi), 2)
            if lose_rsi else None,
            "median": _round(statistics.median(lose_rsi), 2)
            if lose_rsi else None},
        "source_wise": source_wise,
        "timeframe_wise": tf_wise,
        "data_quality": quality,
        "note": ("RSI sirf record se hai; record mein na ho to "
                 "maloom_nahi bucket, andaza nahi. Band 30 se kam "
                 "bucket par natija pakka nahi; qaida is diary "
                 "se nahi badalta."),
    }


def write_snapshot(now: datetime | None = None,
                   target: Path | None = None,
                   root: Path | None = None) -> dict:
    rows, quality = collect_trades(root)
    report = build_report(rows, quality, now=now)
    dest = Path(target) if target else snapshot_path()
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(f".{dest.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(report, ensure_ascii=False, indent=1)
                   + "\n", encoding="utf-8")
    os.replace(tmp, dest)
    return report


def _fmt(value, digits=4, sign=False):
    if value is None:
        return "—"
    return f"{value:+.{digits}f}" if sign else f"{value:.{digits}f}"


def _line(label: str, b: dict) -> str:
    return (f"{label}: band {b['band_trade']} · win {b['win']} "
            f"({_fmt(b['win_pct'], 2)}%) · lose {b['lose']} "
            f"({_fmt(b['lose_pct'], 2)}%) · net "
            f"{_fmt(b['net_pnl'], sign=True)} · expectancy "
            f"{_fmt(b['expectancy'], sign=True)} ({b['nishan']}) · "
            f"gross expectancy "
            f"{_fmt(b['gross_expectancy'], sign=True)} · kharch "
            f"{_fmt(b['costs'])} (edge ka "
            f"{_fmt(b['kharch_edge_hissa_pct'], 2)}%) · RSI ausat "
            f"{_fmt(b['rsi_ausat'], 2)} (record "
            f"{b['rsi_record_wali']})")


def report_lines(report: dict) -> list[str]:
    lines = ["Chief RSI bucket expectancy diary "
             "(sirf report, qaida nahi badalta):",
             _line("Kul", report["kul"])]
    for key, _ in BUCKETS:
        lines.append(_line(report["buckets"][key]["label"],
                           report["buckets"][key]))
    m = report["khinchi_muqabla"]
    lines.append(_line("Khinchi entry (long RSI>=65 / short RSI<=35)",
                       m["khinchi"]))
    lines.append(_line("Darmiyan entry", m["darmiyan"]))
    lines.append(_line("Ulta extreme entry", m["ulta_extreme"]))
    lines.append(
        f"Khinchi banam darmiyan expectancy farq "
        f"{_fmt(m['expectancy_farq_khinchi_minus_darmiyan'], sign=True)}"
        f" · {m['halat']}")
    w, l = report["win_rsi"], report["lose_rsi"]
    lines.append(
        f"Entry RSI ausat: win {_fmt(w['ausat'], 2)} "
        f"(ginti {w['ginti']}) · lose {_fmt(l['ausat'], 2)} "
        f"(ginti {l['ginti']})")
    q = report["data_quality"]
    if q.get("kharab_record") or q.get("mirror_duplicate_chhoray"):
        lines.append(
            f"Data quality: kharab {q.get('kharab_record', 0)} · "
            f"mirror duplicate chhoray "
            f"{q.get('mirror_duplicate_chhoray', 0)} (andaza nahi).")
    lines.append(report["note"])
    return lines
