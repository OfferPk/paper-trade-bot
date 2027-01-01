"""ATR volatility bucket expectancy diary — sirf report.

Chief hukm 2027-01-01 18:13 PKT (18:01 hourly idea, sirf Bot wala;
ISP aur Business skip): band farzi trade ATR bucket ke hisaab se
jeet sharah, kharch ke baad expectancy aur net ke saath, taake
saboot mile tez harkat mein kharch edge kha jata hai ya nahi.

Core: tamam asal paper/shadow ledgers ke band trades (mirror
portfolio/daily dobara nahi) ATR% bucket mein: sust <0.25,
darmiyan 0.25-0.5, tez 0.5-1.0, bohat tez >=1.0, maloom nahi.
Har bucket band/win/lose, win%/lose%, gross/kharch/net,
expectancy (band ginti + sample warning ke saath).

ATR sachai: asal ATR record mein ho (atr_pct ya atr/entry) to
basis "asal". Na ho to stop faaslay se andaza sirf wahan jahan
multiplier maloom hai (cohort 1.5, danger skill 1.2/1.5,
leverage/wallet 1.0 floor 0.25% se oopar) aur basis
"stop_se_andaza" saaf label — andaza asal keh kar kabhi nahi.
Baqi "maloom_nahi" bucket, andaza nahi banaya jata.

Enhancements:
1. Kharch edge-kitna-khaya: costs/|gross| %, gross expectancy
   banam net expectancy har bucket.
2. Source aur timeframe wise bucket breakdown.
3. Sust banam tez bucket muqabla satar (expectancy farq).
4. Bucket ATR% ausat/median aur basis (asal/andaza) ginti.
5. Sample label (band 30 se kam warning), kharab/mirror ginti,
   atomic snapshot; fail ho to lagatar scan kabhi nahi rukta.

Koi gate, entry, exit, sizing ya risk qaida nahi badalta. Sirf
farzi paisa; asal paisa/login/order ka koi rasta yahan nahi.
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
    ("sust_0.25_se_kam", "Sust ATR <0.25%"),
    ("darmiyan_0.25_0.5", "Darmiyan ATR 0.25-0.5%"),
    ("tez_0.5_1.0", "Tez ATR 0.5-1.0%"),
    ("bohat_tez_1.0_plus", "Bohat tez ATR >=1.0%"),
    ("maloom_nahi", "ATR maloom nahi"),
)
DANGER_MULT = {"oversold_bounce": 1.2}


def snapshot_path() -> Path:
    override = os.environ.get("PAPER_ATR_BUCKET_SNAPSHOT")
    if override:
        return Path(override)
    return REPO_ROOT / "docs" / "library" / "atr-bucket-diary.json"


def _num(value):
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _round(value, digits=6):
    return None if value is None else round(value, digits)


def bucket_key(atr_pct) -> str:
    if atr_pct is None or atr_pct < 0:
        return "maloom_nahi"
    if atr_pct < 0.25:
        return "sust_0.25_se_kam"
    if atr_pct < 0.5:
        return "darmiyan_0.25_0.5"
    if atr_pct < 1.0:
        return "tez_0.5_1.0"
    return "bohat_tez_1.0_plus"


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


def atr_pct_of(trade: dict, source: str):
    """(atr_pct, basis) — asal, stop_se_andaza, ya maloom_nahi."""
    entry = _num(trade.get("entry"))
    containers = [trade]
    for key in ("signal", "indicators"):
        if isinstance(trade.get(key), dict):
            containers.append(trade[key])
    for box in containers:
        value = _num(box.get("atr_pct"))
        if value is not None and value >= 0:
            return value, "asal"
    for box in containers:
        for key in ("atr", "atr_5m", "atr_value"):
            value = _num(box.get(key))
            if value is not None and entry:
                return value / entry * 100.0, "asal"
    stop_pct = None
    for box in containers:
        stop_pct = _num(box.get("stop_distance_pct"))
        if stop_pct is not None:
            break
    if stop_pct is None:
        stop = _num(trade.get("stop"))
        if stop is not None and entry:
            stop_pct = abs(entry - stop) / entry * 100.0
    if stop_pct is None:
        return None, "maloom_nahi"
    if source.startswith("cohort_"):
        return stop_pct / 1.5, "stop_se_andaza"
    if source == "danger_skills":
        mult = DANGER_MULT.get(str(trade.get("skill") or ""), 1.5)
        return stop_pct / mult, "stop_se_andaza"
    if source.startswith("leverage_") or source == "wallet_20":
        # stop = max(1.0*ATR, 0.25% floor); floor par ATR is se
        # kam ho sakta hai, is liye sirf floor se oopar andaza.
        if stop_pct > 0.25:
            return stop_pct, "stop_se_andaza"
        return None, "maloom_nahi"
    return None, "maloom_nahi"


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
    atr_pct, basis = atr_pct_of(trade, source)
    tf = trade.get("timeframe_minutes", timeframe)
    if tf is None and isinstance(trade.get("signal"), dict):
        tf = trade["signal"].get("timeframe_minutes")
    return {
        "source": source,
        "symbol": str(trade.get("symbol") or "maloom_nahi"),
        "timeframe_minutes": tf,
        "outcome": outcome,
        "pnl": round(pnl, 6),
        "gross_pnl": round(gross, 6),
        "costs": costs,
        "atr_pct": _round(atr_pct, 4),
        "atr_basis": basis,
        "bucket": bucket_key(atr_pct),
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
    atrs = [r["atr_pct"] for r in rows if r["atr_pct"] is not None]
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
        "atr_pct_ausat": _round(statistics.fmean(atrs), 4)
        if atrs else None,
        "atr_pct_median": _round(statistics.median(atrs), 4)
        if atrs else None,
        "basis_asal": sum(r["atr_basis"] == "asal" for r in rows),
        "basis_stop_se_andaza": sum(
            r["atr_basis"] == "stop_se_andaza" for r in rows),
        "basis_maloom_nahi": sum(
            r["atr_basis"] == "maloom_nahi" for r in rows),
        "nishan": confidence_label(band),
        "warning": WARNING if band < 30 else None,
    }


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
    sust = buckets["sust_0.25_se_kam"]["expectancy"]
    tez_rows = (by_bucket.get("tez_0.5_1.0", [])
                + by_bucket.get("bohat_tez_1.0_plus", []))
    tez = _stats(tez_rows)
    muqabla = {
        "sust_expectancy": sust,
        "tez_majmooi": tez,
        "expectancy_farq_tez_minus_sust": (
            _round(tez["expectancy"] - sust)
            if sust is not None and tez["expectancy"] is not None
            else None),
        "halat": ("sample_chhota_saboot_nahi"
                  if buckets["sust_0.25_se_kam"]["band_trade"] < 30
                  or tez["band_trade"] < 30 else "parkha_ja_sakta"),
    }
    return {
        "paper_only": True,
        "warning": ("Sirf farzi paisa, asal paisa/login/order kabhi "
                    "nahi. Munafa zamanat nahi."),
        "chief_hadaf": ("Kharch ke baad musbat expectancy aur "
                        "capital munafe mein; tez harkat mein "
                        "kharch edge khata hai ya nahi, saboot se."),
        "updated_at_pkt": now.isoformat(),
        "kul": _stats(rows),
        "buckets": buckets,
        "sust_banam_tez": muqabla,
        "source_wise": source_wise,
        "timeframe_wise": tf_wise,
        "data_quality": quality,
        "note": ("ATR asal record mein na ho to stop faaslay se "
                 "andaza basis label ke saath hai, asal nahi. "
                 "Band 30 se kam bucket par natija pakka nahi; "
                 "qaida is diary se nahi badalta."),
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
            f"{_fmt(b['kharch_edge_hissa_pct'], 2)}%) · ATR% ausat "
            f"{_fmt(b['atr_pct_ausat'])} · basis asal "
            f"{b['basis_asal']}/andaza "
            f"{b['basis_stop_se_andaza']}/maloom-nahi "
            f"{b['basis_maloom_nahi']}")


def report_lines(report: dict) -> list[str]:
    lines = ["Chief ATR volatility bucket expectancy diary "
             "(sirf report, qaida nahi badalta):",
             _line("Kul", report["kul"])]
    for key, _ in BUCKETS:
        lines.append(_line(report["buckets"][key]["label"],
                           report["buckets"][key]))
    m = report["sust_banam_tez"]
    lines.append(
        f"Sust banam tez: sust expectancy "
        f"{_fmt(m['sust_expectancy'], sign=True)} · tez majmooi "
        f"band {m['tez_majmooi']['band_trade']} expectancy "
        f"{_fmt(m['tez_majmooi']['expectancy'], sign=True)} · "
        f"farq {_fmt(m['expectancy_farq_tez_minus_sust'], sign=True)}"
        f" · {m['halat']}")
    q = report["data_quality"]
    if q.get("kharab_record") or q.get("mirror_duplicate_chhoray"):
        lines.append(
            f"Data quality: kharab {q.get('kharab_record', 0)} · "
            f"mirror duplicate chhoray "
            f"{q.get('mirror_duplicate_chhoray', 0)} (andaza nahi).")
    lines.append(report["note"])
    return lines
