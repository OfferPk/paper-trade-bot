"""Gate-pass margin diary — sirf report.

Chief hukm 2027-01-01 21:17 PKT (21:01 hourly idea, sirf Bot wala;
ISP aur Business skip): jo entry gate pass kare woh har gate se
kitna oopar pass hui, band natijay aur kharch ke baad net ke saath
log ho.

Core: tamam asal paper/shadow ledgers ke band trades (mirror
portfolio/daily dobara nahi), har trade par record shuda gate
values ka margin: value, hadd, margin (value-hadd ya hadd-value)
aur margin hadd ke % mein. Gates: challenge score>=80 aur
stop<=3.5%, cohort volume>=3 + RSI band + cost-cap target>=3x
round-trip cost (0.42%), scalp volume>=1.5 + momentum>=0.15% +
anti-chase<=0.85% + cost-cap (2026-12-27 se pehle 3x=0.42%, baad
5x=0.70% — Chief 2026-12-26 learning hukm), aur har trade par
RR>=1.5 (entry/stop/target se hisaab). Jo gate value record mein
nahi, woh maloom_nahi — andaza nahi. Sab se kamzor (sab se tang)
margin bucket: tang <10%, darmiyan 10-50%, mazboot >=50%.

Enhancements:
1. Gate-wise band/win/lose/net/expectancy + margin ausat/median.
2. Tang pass (<10% margin) banam mazboot pass muqabla har gate.
3. Win banam lose sab se kamzor margin ausat/median.
4. Source-wise hisaab.
5. Sample label (band 30 se kam warning), kharab/mirror ginti,
   atomic snapshot; fail ho to lagatar scan nahi rukta.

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

from .mae_mfe_diary import _costs, _num, _round, direction_of
from .sample_confidence import WARNING, confidence_label

PKT = timezone(timedelta(hours=5))
REPO_ROOT = Path(__file__).resolve().parents[2]
ROUND_TRIP_COST_PCT = 0.14


def snapshot_path() -> Path:
    override = os.environ.get("PAPER_GATE_MARGIN_SNAPSHOT")
    if override:
        return Path(override)
    return REPO_ROOT / "docs" / "library" / "gate-pass-margin-diary.json"


def _gate(name, label, value, hadd, kind="min"):
    if value is None:
        return None
    margin = (value - hadd) if kind == "min" else (hadd - value)
    return {
        "gate": name, "label": label,
        "value": _round(value, 4), "hadd": hadd,
        "margin": _round(margin, 4),
        "margin_pct_of_hadd": _round(100.0 * margin / hadd, 2)
        if hadd else None,
        "pass": margin >= 0,
    }


def gates_of(trade: dict, source: str) -> list[dict]:
    sig = trade.get("signal") if isinstance(
        trade.get("signal"), dict) else {}
    entry, stop, target = (_num(trade.get("entry")),
                           _num(trade.get("stop")),
                           _num(trade.get("target")))
    direction = direction_of(trade)
    gates = []
    def add(g):
        if g is not None:
            gates.append(g)
    if source == "challenge_10_to_100":
        add(_gate("score>=80", "Score >= 80",
                  _num(trade.get("score")), 80.0))
        add(_gate("stop<=3.5%", "Stop faasla <= 3.5%",
                  _num(trade.get("stop_distance_pct")), 3.5, "max"))
    if source.startswith("cohort_"):
        add(_gate("volume>=3_cohort", "Volume >= 3x (cohort)",
                  _num(sig.get("volume_ratio")), 3.0))
        rsi = _num(sig.get("rsi"))
        if rsi is not None and direction in ("long", "short"):
            low, high = (40.0, 70.0) if direction == "long" \
                else (30.0, 60.0)
            dist = min(rsi - low, high - rsi)
            gates.append({
                "gate": "rsi_band_cohort",
                "label": f"RSI band {low:.0f}-{high:.0f} (cohort)",
                "value": rsi, "hadd": [low, high],
                "margin": _round(dist, 4),
                "margin_pct_of_hadd": _round(
                    100.0 * dist / ((high - low) / 2.0), 2),
                "pass": dist >= 0})
        add(_gate("cost_cap_3x_cohort",
                  "Target >= 3x round-trip cost (cohort)",
                  _num(sig.get("target_distance_pct")),
                  ROUND_TRIP_COST_PCT * 3.0))
    if source.startswith("leverage_") or source == "wallet_20":
        add(_gate("volume>=1.5_scalp", "Volume >= 1.5x (scalp)",
                  _num(sig.get("volume_ratio_5m")), 1.5))
        mom = _num(sig.get("momentum_5m_pct"))
        if mom is not None:
            add(_gate("momentum>=0.15_scalp",
                      "|Momentum| >= 0.15% (scalp)",
                      abs(mom), 0.15))
            add(_gate("anti_chase<=0.85_scalp",
                      "|Momentum| <= 0.85% anti-chase (scalp)",
                      abs(mom), 0.85, "max"))
        if entry and target is not None:
            opened = str(trade.get("opened_at") or "")
            multiple = 5.0 if opened >= "2026-12-27" else 3.0
            add(_gate("cost_cap_scalp",
                      "Target >= cost-cap guna round-trip (scalp)",
                      abs(target - entry) / entry * 100.0,
                      ROUND_TRIP_COST_PCT * multiple))
    if entry is not None and stop is not None \
            and target is not None and entry != stop:
        add(_gate("rr>=1.5", "RR >= 1.5",
                  abs(target - entry) / abs(entry - stop), 1.5))
    return gates


def weakest_bucket(gates: list[dict]) -> tuple[str, dict | None]:
    # RR design se aksar bilkul 1.5 hota hai; kamzor bucket signal
    # gates par hai, RR gate-wise alag dikhta hai.
    pcts = [g for g in gates
            if g.get("margin_pct_of_hadd") is not None
            and g["gate"] != "rr>=1.5"]
    if not pcts:
        return "margin_maloom_nahi", None
    weakest = min(pcts, key=lambda g: g["margin_pct_of_hadd"])
    pct = weakest["margin_pct_of_hadd"]
    if pct < 10.0:
        return "tang_pass_10pct_se_kam", weakest
    if pct < 50.0:
        return "darmiyan_pass_10_50pct", weakest
    return "mazboot_pass_50pct_plus", weakest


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
        gross = _num(trade.get("gross_pnl_before_costs"))
    if gross is None:
        gross = pnl + costs
    gates = gates_of(trade, source)
    bucket, weakest = weakest_bucket(gates)
    sig = trade.get("signal") if isinstance(
        trade.get("signal"), dict) else {}
    checks = sig.get("checks") if isinstance(
        sig.get("checks"), dict) else {}
    tf = trade.get("timeframe_minutes", timeframe)
    return {
        "source": source,
        "symbol": str(trade.get("symbol") or "maloom_nahi"),
        "direction": direction_of(trade),
        "timeframe_minutes": tf,
        "outcome": outcome,
        "pnl": round(pnl, 6),
        "gross_pnl": round(gross, 6),
        "costs": costs,
        "gates": gates,
        "gate_ginti": len(gates),
        "checks_pass": sum(1 for v in checks.values() if v),
        "checks_kul": len(checks),
        "sab_se_kamzor_gate": weakest["gate"] if weakest else None,
        "sab_se_kamzor_margin_pct":
            weakest["margin_pct_of_hadd"] if weakest else None,
        "margin_bucket": bucket,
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
        "sab_se_kam": _round(min(vals), 4) if vals else None,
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
        "gross_pnl": _round(sum(r["gross_pnl"] for r in rows)),
        "costs": _round(sum(r["costs"] for r in rows)),
        "expectancy": _round(net / band) if band else None,
        "gate_fail_record": sum(
            any(not g["pass"] for g in r["gates"]) for r in rows),
        "kamzor_margin_pct": _agg(
            [r["sab_se_kamzor_margin_pct"] for r in rows]),
        "nishan": confidence_label(band),
        "warning": WARNING if band < 30 else None,
    }


BUCKETS = (
    ("tang_pass_10pct_se_kam", "Tang pass (kamzor margin <10%)"),
    ("darmiyan_pass_10_50pct", "Darmiyan pass (10-50%)"),
    ("mazboot_pass_50pct_plus", "Mazboot pass (>=50%)"),
    ("margin_maloom_nahi", "Margin maloom nahi"),
)


def _gate_wise(rows):
    per_gate = defaultdict(list)
    labels = {}
    for row in rows:
        for gate in row["gates"]:
            per_gate[gate["gate"]].append((row, gate))
            labels[gate["gate"]] = gate["label"]
    result = {}
    for name in sorted(per_gate):
        pairs = per_gate[name]
        tang = [r for r, g in pairs
                if g["margin_pct_of_hadd"] is not None
                and g["margin_pct_of_hadd"] < 10.0]
        mazboot = [r for r, g in pairs
                   if g["margin_pct_of_hadd"] is not None
                   and g["margin_pct_of_hadd"] >= 50.0]
        result[name] = {
            "label": labels[name],
            **_stats([r for r, _ in pairs]),
            "margin_pct": _agg([g["margin_pct_of_hadd"]
                                for _, g in pairs]),
            "tang_pass": _stats(tang),
            "mazboot_pass": _stats(mazboot),
        }
    return result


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
        by_bucket[row["margin_bucket"]].append(row)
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
                        "capital munafe mein; gate margin saboot "
                        "se jaancha jaye ke tang pass natija "
                        "kharab karta hai ya nahi."),
        "updated_at_pkt": now.isoformat(),
        "kul": _stats(rows),
        "win": _stats([r for r in rows if r["outcome"] == "win"]),
        "lose": _stats([r for r in rows
                        if r["outcome"] in ("lose", "liquidation")]),
        "margin_buckets": {key: {"label": label,
                                 **_stats(by_bucket.get(key, []))}
                           for key, label in BUCKETS},
        "gate_wise": _gate_wise(rows),
        "source_wise": source_wise,
        "trades": rows,
        "data_quality": quality,
        "note": ("Margin sirf record shuda gate values par hai; jo "
                 "value record mein nahi woh maloom_nahi, andaza "
                 "nahi. Kamzor bucket signal gates par hai; RR "
                 "design se aksar bilkul 1.5 hota hai is liye "
                 "gate-wise alag hai. Scalp cost-cap hadd "
                 "2026-12-27 se pehle "
                 "3x, baad 5x. Band 30 se kam group par natija "
                 "pakka nahi; qaida is diary se nahi badalta."),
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
            f"kamzor margin ausat "
            f"{_fmt(b['kamzor_margin_pct']['ausat'], 2)}% "
            f"(ginti {b['kamzor_margin_pct']['ginti']})")


def report_lines(report: dict) -> list[str]:
    lines = ["Chief gate-pass margin diary (sirf report, qaida "
             "nahi badalta):",
             _line("Kul", report["kul"]),
             _line("Win", report["win"]),
             _line("Lose", report["lose"])]
    for key, _ in BUCKETS:
        lines.append(_line(report["margin_buckets"][key]["label"],
                           report["margin_buckets"][key]))
    for name, gate in report["gate_wise"].items():
        lines.append(
            f"{gate['label']}: band {gate['band_trade']} · win "
            f"{_fmt(gate['win_pct'], 2)}% · net "
            f"{_fmt(gate['net_pnl'], sign=True)} · expectancy "
            f"{_fmt(gate['expectancy'], sign=True)} · margin ausat "
            f"{_fmt(gate['margin_pct']['ausat'], 2)}% median "
            f"{_fmt(gate['margin_pct']['median'], 2)}% · tang "
            f"band {gate['tang_pass']['band_trade']} net "
            f"{_fmt(gate['tang_pass']['net_pnl'], sign=True)} · "
            f"mazboot band {gate['mazboot_pass']['band_trade']} "
            f"net {_fmt(gate['mazboot_pass']['net_pnl'], sign=True)}")
    q = report["data_quality"]
    if q.get("kharab_record") or q.get("mirror_duplicate_chhoray"):
        lines.append(
            f"Data quality: kharab {q.get('kharab_record', 0)} · "
            f"mirror duplicate chhoray "
            f"{q.get('mirror_duplicate_chhoray', 0)} (andaza nahi).")
    lines.append(report["note"])
    return lines
