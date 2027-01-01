"""Capital drawdown diary — sab se bari capital girawat, roz log.

Chief hukm 2027-01-01 14:07 PKT (14:01 hourly idea, sirf Bot wala):
$1000 portfolio aur cohort ki sab se bari capital girawat kharch ke
baad net ke saath roz log ho, taake musbat expectancy ke saath
khatra bhi saboot se nazar aaye. Sirf report, qaida tabdeeli nahi.

Core: band trades ke net pnl (kharch ke baad) se equity curve.
Portfolio shuru balance 1000 farzi se; cohort (15m/30m/60m alag aur
majmooi) cumulative net curve se (reset.py wala hisaab, shuru 0).
Peak-to-trough sab se bari girawat USDT aur peak ke % mein, peak
aur trough ka waqt PKT, roz (PKT tareekh) equity/net/drawdown log.

Enhancements:
1. Abhi ki girawat peak se, wapas peak tak recovery % darkaar,
   paani ke neechay (underwater) muddat.
2. Roz ka log aakhri 30 din: din net, din aakhir equity, us din
   tak sab se bari girawat.
3. Expectancy, win %, gross/kharch/net saath — munafa aur khatra
   ek hi nazar mein (naya hadaf 2027-01-01).
4. Sab se lambi haar lari aur sab se lambi underwater muddat.
5. Sample/coverage label, kharab record ginti, atomic snapshot;
   fail ho to scan kabhi nahi rukta. Khuli trade equity mein nahi
   (natija abhi nahi, andaza nahi).

Koi gate, entry, exit, sizing ya risk qaida nahi badalta. Sirf
farzi paisa; asal paisa/login/order ka koi rasta yahan nahi.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

PKT = timezone(timedelta(hours=5))
REPO_ROOT = Path(__file__).resolve().parents[2]
COHORT_KEYS = ("15m", "30m", "60m")


def portfolio_path() -> Path:
    override = os.environ.get("PAPER_DRAWDOWN_PORTFOLIO_SOURCE")
    if override:
        return Path(override)
    return REPO_ROOT / "docs" / "library" / "portfolio.json"


def cohorts_path() -> Path:
    override = os.environ.get("PAPER_DRAWDOWN_COHORTS_SOURCE")
    if override:
        return Path(override)
    return REPO_ROOT / "data" / "cohorts.json"


def snapshot_path() -> Path:
    override = os.environ.get("PAPER_DRAWDOWN_SNAPSHOT")
    if override:
        return Path(override)
    return REPO_ROOT / "docs" / "library" / "capital-drawdown-diary.json"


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


def _round(value, digits=6):
    return None if value is None else round(value, digits)


def _trades(raw_list) -> tuple[list[dict], int]:
    trades, kharab = [], 0
    for raw in raw_list or []:
        if not isinstance(raw, dict):
            kharab += 1
            continue
        exit_at = (_parse(raw.get("exit_at"))
                   or _parse(raw.get("exit_detected_at")))
        pnl = _float(raw.get("pnl"))
        if exit_at is None or pnl is None:
            kharab += 1
            continue
        outcome = str(raw.get("outcome") or "").lower()
        if outcome not in ("win", "lose", "breakeven"):
            outcome = ("win" if pnl > 0 else
                       "lose" if pnl < 0 else "breakeven")
        trades.append({
            "symbol": str(raw.get("symbol") or "?"),
            "outcome": outcome,
            "pnl": pnl,
            "gross_pnl": _float(raw.get("gross_pnl")),
            "costs": _float(raw.get("costs")),
            "exit_at": exit_at,
        })
    trades.sort(key=lambda t: t["exit_at"])
    return trades, kharab


def _curve(trades: list[dict], start: float,
           started: datetime | None) -> dict:
    """Equity curve par peak-to-trough drawdown hisaab."""
    equity = start
    peak, peak_at = start, started
    max_dd, max_dd_peak, max_dd_peak_at = 0.0, start, started
    max_dd_trough, max_dd_trough_at = start, started
    # Underwater: peak ke neechay guzra waqt (band trade points par)
    underwater_since = None
    longest_underwater_h = 0.0
    haar_lari = sab_haar_lari = 0
    points = []  # (exit_at, equity, day_net_jama)
    for t in trades:
        equity += t["pnl"]
        points.append((t["exit_at"], equity, t))
        if t["outcome"] == "lose":
            haar_lari += 1
            sab_haar_lari = max(sab_haar_lari, haar_lari)
        else:
            haar_lari = 0
        if equity >= peak:
            if underwater_since is not None:
                longest_underwater_h = max(
                    longest_underwater_h,
                    (t["exit_at"] - underwater_since)
                    .total_seconds() / 3600)
                underwater_since = None
            peak, peak_at = equity, t["exit_at"]
        else:
            if underwater_since is None:
                underwater_since = peak_at or t["exit_at"]
            dd = peak - equity
            if dd > max_dd:
                max_dd = dd
                max_dd_peak, max_dd_peak_at = peak, peak_at
                max_dd_trough, max_dd_trough_at = equity, t["exit_at"]
    band = len(trades)
    win = sum(1 for t in trades if t["outcome"] == "win")
    lose = sum(1 for t in trades if t["outcome"] == "lose")
    gross = sum(t["gross_pnl"] or 0.0 for t in trades)
    costs = sum(t["costs"] or 0.0 for t in trades)
    net = equity - start
    abhi_dd = peak - equity
    # Roz ka log: har PKT tareekh din net, aakhir equity, us waqt
    # tak ki sab se bari girawat
    roz: dict[str, dict] = {}
    run_peak, run_max_dd = start, 0.0
    for exit_at, eq, t in points:
        run_peak = max(run_peak, eq)
        run_max_dd = max(run_max_dd, run_peak - eq)
        key = exit_at.date().isoformat()
        row = roz.setdefault(key, {
            "tareekh_pkt": key, "band_trade": 0, "win": 0,
            "lose": 0, "din_net": 0.0})
        row["band_trade"] += 1
        row["win"] += 1 if t["outcome"] == "win" else 0
        row["lose"] += 1 if t["outcome"] == "lose" else 0
        row["din_net"] = _round(row["din_net"] + t["pnl"])
        row["din_aakhir_equity"] = _round(eq)
        row["us_din_tak_sab_bari_girawat"] = _round(run_max_dd)
        row["peak_se_girawat"] = _round(run_peak - eq)
    return {
        "shuru_capital": _round(start),
        "abhi_equity": _round(equity),
        "peak_equity": _round(peak),
        "peak_at_pkt": peak_at.isoformat() if peak_at else None,
        "band_trade": band,
        "win": win,
        "lose": lose,
        "win_pct": _round(100.0 * win / band, 2) if band else None,
        "lose_pct": _round(100.0 * lose / band, 2) if band else None,
        "gross_pnl": _round(gross),
        "costs": _round(costs),
        "net_pnl": _round(net),
        "expectancy": _round(net / band) if band else None,
        "sab_se_bari_girawat": _round(max_dd),
        "sab_se_bari_girawat_pct": (
            _round(100.0 * max_dd / max_dd_peak, 4)
            if max_dd_peak else None),
        "girawat_peak_equity": _round(max_dd_peak),
        "girawat_peak_at_pkt": (max_dd_peak_at.isoformat()
                                if max_dd_peak_at else None),
        "girawat_trough_equity": _round(max_dd_trough),
        "girawat_trough_at_pkt": (max_dd_trough_at.isoformat()
                                  if max_dd_trough_at else None),
        "abhi_peak_se_girawat": _round(abhi_dd),
        "abhi_peak_se_girawat_pct": (
            _round(100.0 * abhi_dd / peak, 4) if peak else None),
        "wapas_peak_recovery_pct_darkaar": (
            _round(100.0 * abhi_dd / equity, 4)
            if abhi_dd > 0 and equity > 0 else 0.0),
        "underwater_hai": abhi_dd > 0,
        "underwater_since_pkt": (underwater_since.isoformat()
                                 if underwater_since else None),
        "sab_se_lambi_underwater_ghantay": _round(
            longest_underwater_h, 2),
        "sab_se_lambi_haar_lari": sab_haar_lari,
        "roz_log": [roz[k] for k in sorted(roz)][-30:],
        "sample_halat": ("band_trade_20_se_kam_saboot_nahi"
                         if band < 20 else "sample_20_plus"),
    }


def build_diary(portfolio: dict, cohorts: dict,
                now: datetime | None = None) -> dict:
    now = (now or datetime.now(PKT)).astimezone(PKT)
    start = _float(portfolio.get("start_balance")) or 1000.0
    started = _parse(portfolio.get("started_at_pkt"))
    p_trades, p_kharab = _trades(portfolio.get("closed_trades"))
    portfolio_dd = _curve(p_trades, start, started)
    open_trade = portfolio.get("open_trade")
    portfolio_dd["khuli_trade"] = (
        {"symbol": open_trade.get("symbol"),
         "direction": open_trade.get("direction")}
        if isinstance(open_trade, dict) else None)
    portfolio_dd["balance_record"] = _float(portfolio.get("balance"))

    cohort_data = cohorts.get("cohorts") or {}
    anchor = _parse(cohorts.get("rotation_anchor_pkt"))
    cohort_dd, kul_cohort_trades, c_kharab = {}, [], 0
    for key in COHORT_KEYS:
        raw = (cohort_data.get(key) or {}).get("closed_trades")
        trades, kharab = _trades(raw)
        c_kharab += kharab
        kul_cohort_trades.extend(trades)
        cohort_dd[key] = _curve(trades, 0.0, anchor)
    kul_cohort_trades.sort(key=lambda t: t["exit_at"])
    cohort_majmooi = _curve(kul_cohort_trades, 0.0, anchor)

    return {
        "paper_only": True,
        "warning": ("Sirf farzi paisa, asal paisa/login/order kabhi "
                    "nahi. Munafa zamanat nahi."),
        "chief_hadaf": ("Kharch ke baad musbat expectancy aur "
                        "capital munafe mein; drawdown khatra "
                        "saboot se nazar aaye."),
        "updated_at_pkt": now.isoformat(),
        "portfolio_1000": portfolio_dd,
        "cohort_majmooi": cohort_majmooi,
        "cohort_wise": cohort_dd,
        "kharab_record": p_kharab + c_kharab,
        "note": ("Equity band trades ke net pnl (kharch ke baad) se "
                 "hai; khuli trade shamil nahi, andaza nahi. "
                 "Portfolio shuru 1000 farzi, cohort cumulative "
                 "net curve shuru 0 se hai is liye cohort % peak "
                 "equity par hai aur peak 0 ho to % — hai. "
                 "Sample 20 band se kam ho to saboot nahi."),
    }


def _load(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def write_snapshot(now: datetime | None = None,
                   portfolio_source: Path | None = None,
                   cohorts_source: Path | None = None,
                   target: Path | None = None) -> dict:
    diary = build_diary(
        _load(Path(portfolio_source) if portfolio_source
              else portfolio_path()),
        _load(Path(cohorts_source) if cohorts_source
              else cohorts_path()),
        now=now)
    dest = Path(target) if target else snapshot_path()
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(f".{dest.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(diary, ensure_ascii=False, indent=1)
                   + "\n", encoding="utf-8")
    os.replace(tmp, dest)
    return diary


def _fmt(value, digits=4, sign=False):
    if value is None:
        return "—"
    return f"{value:+.{digits}f}" if sign else f"{value:.{digits}f}"


def _line(label: str, b: dict) -> str:
    return (
        f"{label}: band {b['band_trade']} · win {b['win']} "
        f"({_fmt(b['win_pct'], 2)}%) · lose {b['lose']} "
        f"({_fmt(b['lose_pct'], 2)}%) · net "
        f"{_fmt(b['net_pnl'], sign=True)} · expectancy "
        f"{_fmt(b['expectancy'], sign=True)} · equity "
        f"{_fmt(b['abhi_equity'])} · peak {_fmt(b['peak_equity'])}"
        f" · sab se bari girawat "
        f"{_fmt(b['sab_se_bari_girawat'])} "
        f"({_fmt(b['sab_se_bari_girawat_pct'], 2)}%) · abhi peak "
        f"se girawat {_fmt(b['abhi_peak_se_girawat'])} "
        f"({_fmt(b['abhi_peak_se_girawat_pct'], 2)}%) · "
        f"{b['sample_halat']}")


def report_lines(diary: dict) -> list[str]:
    lines = [
        "Chief capital drawdown diary (sirf report, qaida nahi):",
        _line("$1000 portfolio", diary["portfolio_1000"]),
        _line("Cohort majmooi", diary["cohort_majmooi"]),
    ]
    for key in COHORT_KEYS:
        lines.append(_line(f"Cohort {key}",
                           diary["cohort_wise"][key]))
    p = diary["portfolio_1000"]
    if p["roz_log"]:
        aakhri = p["roz_log"][-1]
        lines.append(
            f"Portfolio roz log aakhri din {aakhri['tareekh_pkt']}: "
            f"band {aakhri['band_trade']} · din net "
            f"{_fmt(aakhri['din_net'], sign=True)} · equity "
            f"{_fmt(aakhri['din_aakhir_equity'])}")
    if diary["kharab_record"]:
        lines.append(
            f"Kharab/missing record {diary['kharab_record']} "
            "ginti se bahar (andaza nahi).")
    return lines
