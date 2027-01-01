"""MAE/MFE diary — sirf report.

Chief hukm 2027-01-01 21:06 PKT (20:01 hourly idea, sirf Bot wala;
ISP aur Business skip): har band farzi trade par entry ke baad sab
se zyada khilaf (MAE) aur sab se zyada haq mein (MFE) harkat kharch
ke baad net ke saath log ho, taake stop/target faasla saboot se
jaancha jaye.

Core: tamam asal paper/shadow ledgers ke band trades (mirror
portfolio/daily dobara nahi), har trade ki satar: MAE R, MFE R,
net, expectancy group-wise (kul/win/lose/stop-exit/target-exit/
time-exit).

Sachai saaf hai: asal MAE/MFE sirf wahan jahan record mein darj hai
(challenge mae_r/mfe_r, basis "asal_record"). Baqi trades mein
andar ki harkat darj nahi, is liye sirf pakki hadd di jati hai
(basis "hadd_kam_az_kam"): stop exit par MAE kam az kam 1R, target
exit par MFE kam az kam target R, warna exit harkat jitni hadd.
Hadd asal qeemat keh kar kabhi nahi di jati; jo maloom nahi woh
maloom_nahi hai.

Enhancements:
1. Win banam lose MAE/MFE ausat/median — jeet pehle kitna khilaf
   gayi, haar haq mein kitna gayi thi.
2. Stop-exit trades ka MFE hadd aur target-exit ka MAE hadd —
   stop/target faasla jaanch.
3. Giveback: asal MFE minus realized R (jahan dono darj hon).
4. MAE bucket (0.5R se kam / 0.5-1R / 1R+) jeet sharah + net.
5. Sample label (band 30 se kam warning), basis/kharab/mirror
   ginti, atomic snapshot; fail ho to lagatar scan nahi rukta.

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


def snapshot_path() -> Path:
    override = os.environ.get("PAPER_MAE_MFE_SNAPSHOT")
    if override:
        return Path(override)
    return REPO_ROOT / "docs" / "library" / "mae-mfe-diary.json"


def _num(value):
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _round(value, digits=6):
    return None if value is None else round(value, digits)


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


def direction_of(trade: dict) -> str:
    raw = str(trade.get("direction") or "").lower()
    if raw in ("long", "short"):
        return raw
    entry, stop = _num(trade.get("entry")), _num(trade.get("stop"))
    if entry is not None and stop is not None and stop != entry:
        return "long" if stop < entry else "short"
    return "maloom_nahi"


def exit_kind(trade: dict) -> str:
    reason = str(trade.get("exit_reason") or "").lower()
    if "liquidat" in reason:
        return "liquidation"
    if "time" in reason:
        return "time"
    if "target" in reason:
        return "target"
    if "stop" in reason:
        return "stop"
    return "maloom_nahi"


def mae_mfe_of(trade: dict):
    """(mae_r, mae_basis, mfe_r, mfe_basis, target_r, exit_r)."""
    entry = _num(trade.get("entry"))
    stop = _num(trade.get("stop"))
    target = _num(trade.get("target"))
    exit_price = _num(trade.get("exit"))
    direction = direction_of(trade)
    risk = abs(entry - stop) if entry is not None \
        and stop is not None and entry != stop else None
    target_r = (abs(target - entry) / risk
                if risk and target is not None else None)
    exit_r = None
    if risk and exit_price is not None \
            and direction in ("long", "short"):
        move = (exit_price - entry) if direction == "long" \
            else (entry - exit_price)
        exit_r = move / risk
    # v2 post-entry band candles se hai; legacy mae_r/mfe_r kuch
    # record mein pre-entry contaminated tha, is liye v2 pehle.
    # candles_used 0 ho to v2 0.0 data nahi hai, maloom_nahi.
    candles_used = _num(trade.get("mfe_mae_candles_used"))
    if "mae_r_v2" in trade or "mfe_r_v2" in trade:
        if candles_used:
            mae = _num(trade.get("mae_r_v2"))
            mfe = _num(trade.get("mfe_r_v2"))
        else:
            mae = mfe = None
    else:
        mae = _num(trade.get("mae_r"))
        mfe = _num(trade.get("mfe_r"))
    mae_basis = "asal_record" if mae is not None else "maloom_nahi"
    mfe_basis = "asal_record" if mfe is not None else "maloom_nahi"
    kind = exit_kind(trade)
    if mae is None:
        if kind in ("stop", "liquidation"):
            mae, mae_basis = 1.0, "hadd_kam_az_kam"
        elif exit_r is not None and exit_r < 0:
            mae, mae_basis = abs(exit_r), "hadd_kam_az_kam"
    if mfe is None:
        if kind == "target" and target_r is not None:
            mfe, mfe_basis = target_r, "hadd_kam_az_kam"
        elif exit_r is not None and exit_r > 0:
            mfe, mfe_basis = exit_r, "hadd_kam_az_kam"
    return (_round(mae, 4), mae_basis, _round(mfe, 4), mfe_basis,
            _round(target_r, 4), _round(exit_r, 4))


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
    mae, mae_basis, mfe, mfe_basis, target_r, exit_r = \
        mae_mfe_of(trade)
    realized_r = _num(trade.get("r_multiple"))
    giveback = (round(mfe - realized_r, 4)
                if mfe is not None and mfe_basis == "asal_record"
                and realized_r is not None else None)
    tf = trade.get("timeframe_minutes", timeframe)
    if tf is None and isinstance(trade.get("signal"), dict):
        tf = trade["signal"].get("timeframe_minutes")
    return {
        "source": source,
        "symbol": str(trade.get("symbol") or "maloom_nahi"),
        "direction": direction_of(trade),
        "timeframe_minutes": tf,
        "outcome": outcome,
        "exit_kind": exit_kind(trade),
        "exit_reason": trade.get("exit_reason"),
        "pnl": round(pnl, 6),
        "gross_pnl": round(gross, 6),
        "costs": costs,
        "mae_r": mae,
        "mae_basis": mae_basis,
        "mfe_r": mfe,
        "mfe_basis": mfe_basis,
        "target_r": target_r,
        "exit_r": exit_r,
        "realized_r": _round(realized_r, 4),
        "giveback_r": giveback,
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


def _agg(values):
    vals = [v for v in values if v is not None]
    return {
        "ginti": len(vals),
        "ausat": _round(statistics.fmean(vals), 4) if vals else None,
        "median": _round(statistics.median(vals), 4)
        if vals else None,
        "sab_se_zyada": _round(max(vals), 4) if vals else None,
    }


def _stats(rows: list[dict]) -> dict:
    band = len(rows)
    win = sum(r["outcome"] == "win" for r in rows)
    lose = sum(r["outcome"] in ("lose", "liquidation")
               for r in rows)
    net = sum(r["pnl"] for r in rows)
    return {
        "band_trade": band,
        "win": win,
        "lose": lose,
        "win_pct": _round(100.0 * win / band, 2) if band else None,
        "lose_pct": _round(100.0 * lose / band, 2)
        if band else None,
        "net_pnl": _round(net),
        "costs": _round(sum(r["costs"] for r in rows)),
        "expectancy": _round(net / band) if band else None,
        "mae_asal": _agg([r["mae_r"] for r in rows
                          if r["mae_basis"] == "asal_record"]),
        "mfe_asal": _agg([r["mfe_r"] for r in rows
                          if r["mfe_basis"] == "asal_record"]),
        "mae_hadd": _agg([r["mae_r"] for r in rows
                          if r["mae_basis"] == "hadd_kam_az_kam"]),
        "mfe_hadd": _agg([r["mfe_r"] for r in rows
                          if r["mfe_basis"] == "hadd_kam_az_kam"]),
        "mae_maloom_nahi": sum(
            r["mae_basis"] == "maloom_nahi" for r in rows),
        "mfe_maloom_nahi": sum(
            r["mfe_basis"] == "maloom_nahi" for r in rows),
        "giveback_r": _agg([r["giveback_r"] for r in rows]),
        "target_r_ausat": _agg([r["target_r"] for r in rows])["ausat"],
        "nishan": confidence_label(band),
        "warning": WARNING if band < 30 else None,
    }


def mae_bucket(row) -> str:
    if row["mae_r"] is None:
        return "mae_maloom_nahi"
    if row["mae_r"] < 0.5:
        return "mae_0.5r_se_kam"
    if row["mae_r"] < 1.0:
        return "mae_0.5_1r"
    return "mae_1r_plus"


BUCKETS = (
    ("mae_0.5r_se_kam", "MAE 0.5R se kam"),
    ("mae_0.5_1r", "MAE 0.5-1R"),
    ("mae_1r_plus", "MAE 1R ya zyada"),
    ("mae_maloom_nahi", "MAE maloom nahi"),
)


def build_report(rows=None, quality=None,
                 now: datetime | None = None) -> dict:
    now = (now or datetime.now(PKT)).astimezone(PKT)
    if rows is None:
        rows, quality = collect_trades()
    quality = quality or {"kharab_record": 0,
                          "mirror_duplicate_chhoray": 0,
                          "source_files": {}}
    groups = {
        "kul": rows,
        "win": [r for r in rows if r["outcome"] == "win"],
        "lose": [r for r in rows
                 if r["outcome"] in ("lose", "liquidation")],
        "stop_exit": [r for r in rows
                      if r["exit_kind"] in ("stop", "liquidation")],
        "target_exit": [r for r in rows
                        if r["exit_kind"] == "target"],
        "time_exit": [r for r in rows if r["exit_kind"] == "time"],
    }
    by_bucket = defaultdict(list)
    for row in rows:
        by_bucket[mae_bucket(row)].append(row)
    source_wise = {}
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["source"]].append(row)
    for name in sorted(grouped):
        source_wise[name] = _stats(grouped[name])
    return {
        "paper_only": True,
        "warning": ("Sirf farzi paisa, asal paisa/login/order kabhi "
                    "nahi. Munafa zamanat nahi."),
        "chief_hadaf": ("Kharch ke baad musbat expectancy aur "
                        "capital munafe mein; stop/target faasla "
                        "MAE/MFE saboot se jaancha jaye."),
        "updated_at_pkt": now.isoformat(),
        "groups": {name: _stats(group)
                   for name, group in groups.items()},
        "mae_buckets": {key: {"label": label,
                              **_stats(by_bucket.get(key, []))}
                        for key, label in BUCKETS},
        "source_wise": source_wise,
        "trades": rows,
        "data_quality": quality,
        "note": ("Asal MAE/MFE sirf record walay trades par hai; "
                 "baqi hadd_kam_az_kam pakki hadd hai, asal qeemat "
                 "nahi. Band 30 se kam group par natija pakka "
                 "nahi; qaida is diary se nahi badalta."),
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
            f"MAE asal ausat {_fmt(b['mae_asal']['ausat'])}R "
            f"(ginti {b['mae_asal']['ginti']}) · MFE asal ausat "
            f"{_fmt(b['mfe_asal']['ausat'])}R "
            f"(ginti {b['mfe_asal']['ginti']}) · MAE hadd ausat "
            f"{_fmt(b['mae_hadd']['ausat'])}R "
            f"(ginti {b['mae_hadd']['ginti']}) · MFE hadd ausat "
            f"{_fmt(b['mfe_hadd']['ausat'])}R "
            f"(ginti {b['mfe_hadd']['ginti']}) · maloom-nahi "
            f"MAE {b['mae_maloom_nahi']}/MFE "
            f"{b['mfe_maloom_nahi']} · giveback ausat "
            f"{_fmt(b['giveback_r']['ausat'])}R "
            f"(ginti {b['giveback_r']['ginti']})")


def report_lines(report: dict) -> list[str]:
    lines = ["Chief MAE/MFE diary (sirf report, qaida nahi "
             "badalta):"]
    for name, label in (("kul", "Kul"), ("win", "Win"),
                        ("lose", "Lose"),
                        ("stop_exit", "Stop exit"),
                        ("target_exit", "Target exit"),
                        ("time_exit", "Time exit")):
        lines.append(_line(label, report["groups"][name]))
    for key, _ in BUCKETS:
        lines.append(_line(report["mae_buckets"][key]["label"],
                           report["mae_buckets"][key]))
    q = report["data_quality"]
    if q.get("kharab_record") or q.get("mirror_duplicate_chhoray"):
        lines.append(
            f"Data quality: kharab {q.get('kharab_record', 0)} · "
            f"mirror duplicate chhoray "
            f"{q.get('mirror_duplicate_chhoray', 0)} (andaza nahi).")
    lines.append(report["note"])
    return lines
