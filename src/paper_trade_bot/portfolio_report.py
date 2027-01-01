"""Chief report format — $1000 portfolio muddat-war hisaab.

Chief hukm 2027-01-01 10:26-10:28 PKT: naya hadaf kharch ke baad
musbat expectancy aur capital ka munafe mein jana hai; 80/20 jeet
sharah hadaf khatam. Trade count sirf hisaab ke liye hai, hadaf nahi.
Har report: kul trades, win ginti, lose ginti, win % overall,
lose % overall, kharch ke baad expectancy aur net. $1000 farzi
portfolio par majmooi faida/nuqsan alag muddaton mein: 12 ghantay,
24 ghantay, 3 din, 7 din, 10 din, 15 din, 30 din. Dashboard par
bhi yehi muddat-war hisaab.

Core: portfolio.json ke asal band trades, exit waqt PKT se rolling
muddat ginti. Khuli trade kul total mein hai, win/lose % band
trades par hai (khuli ka natija abhi nahi).

Enhancements:
1. Expectancy, profit factor, ausat jeet/haar har muddat mein.
2. Capital par return % aur kharch ka gross se hissa.
3. Har muddat ki sab se achi/buri trade.
4. Muddat coverage label: portfolio muddat se naya ho to
   data_muddat_se_kam saaf likha, purana andaza nahi.
5. Kharab/missing record ginti, atomic snapshot; fail ho to
   scan kabhi nahi rukta.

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
WINDOWS = (
    ("12_ghantay", "12 ghantay", timedelta(hours=12)),
    ("24_ghantay", "24 ghantay", timedelta(hours=24)),
    ("3_din", "3 din", timedelta(days=3)),
    ("7_din", "7 din", timedelta(days=7)),
    ("10_din", "10 din", timedelta(days=10)),
    ("15_din", "15 din", timedelta(days=15)),
    ("30_din", "30 din", timedelta(days=30)),
)


def portfolio_path() -> Path:
    override = os.environ.get("PAPER_PORTFOLIO_REPORT_SOURCE")
    if override:
        return Path(override)
    return REPO_ROOT / "docs" / "library" / "portfolio.json"


def snapshot_path() -> Path:
    override = os.environ.get("PAPER_PORTFOLIO_REPORT_SNAPSHOT")
    if override:
        return Path(override)
    return REPO_ROOT / "docs" / "library" / "portfolio-report.json"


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


def _bucket(trades: list[dict], start_balance: float) -> dict:
    band = len(trades)
    win = sum(1 for t in trades if t["outcome"] == "win")
    lose = sum(1 for t in trades if t["outcome"] == "lose")
    breakeven = sum(1 for t in trades if t["outcome"] == "breakeven")
    gross = sum(t["gross_pnl"] or 0.0 for t in trades)
    costs = sum(t["costs"] or 0.0 for t in trades)
    net = sum(t["pnl"] for t in trades)
    jeet_raqam = sum(t["pnl"] for t in trades if t["pnl"] > 0)
    haar_raqam = -sum(t["pnl"] for t in trades if t["pnl"] < 0)
    best = max(trades, key=lambda t: t["pnl"], default=None)
    worst = min(trades, key=lambda t: t["pnl"], default=None)

    def brief(t):
        if t is None:
            return None
        return {"symbol": t["symbol"], "outcome": t["outcome"],
                "net_pnl": _round(t["pnl"]),
                "exit_at_pkt": t["exit_at"].isoformat()}

    return {
        "band_trade": band,
        "win": win,
        "lose": lose,
        "breakeven": breakeven,
        "win_pct": _round(100.0 * win / band, 2) if band else None,
        "lose_pct": _round(100.0 * lose / band, 2) if band else None,
        "gross_pnl": _round(gross),
        "costs": _round(costs),
        "net_pnl": _round(net),
        "faida_ya_nuqsan": ("faida" if net > 0 else
                            "nuqsan" if net < 0 else "barabar"),
        "expectancy": _round(net / band) if band else None,
        "profit_factor": (_round(jeet_raqam / haar_raqam, 4)
                          if haar_raqam > 0 else None),
        "ausat_jeet": _round(jeet_raqam / win) if win else None,
        "ausat_haar": _round(-haar_raqam / lose) if lose else None,
        "capital_return_pct": (_round(100.0 * net / start_balance, 4)
                               if start_balance else None),
        "kharch_gross_ka_hissa_pct": (
            _round(100.0 * costs / abs(gross), 2) if gross else None),
        "sab_se_achi_trade": brief(best),
        "sab_se_buri_trade": brief(worst),
    }


def build_report(portfolio: dict,
                 now: datetime | None = None) -> dict:
    now = (now or datetime.now(PKT)).astimezone(PKT)
    start_balance = _float(portfolio.get("start_balance")) or 1000.0
    started = _parse(portfolio.get("started_at_pkt"))
    trades, kharab = [], 0
    for raw in portfolio.get("closed_trades") or []:
        if not isinstance(raw, dict):
            kharab += 1
            continue
        exit_at = (_parse(raw.get("exit_at"))
                   or _parse(raw.get("exit_detected_at")))
        pnl = _float(raw.get("pnl"))
        outcome = str(raw.get("outcome") or "").lower()
        if outcome not in ("win", "lose", "breakeven"):
            outcome = ("win" if pnl is not None and pnl > 0 else
                       "lose" if pnl is not None and pnl < 0 else
                       "breakeven" if pnl is not None else "")
        if exit_at is None or pnl is None or not outcome:
            kharab += 1
            continue
        trades.append({
            "symbol": str(raw.get("symbol") or "?"),
            "outcome": outcome,
            "pnl": pnl,
            "gross_pnl": _float(raw.get("gross_pnl")),
            "costs": _float(raw.get("costs")),
            "exit_at": exit_at,
        })
    trades.sort(key=lambda t: t["exit_at"])
    open_trade = portfolio.get("open_trade")
    overall = _bucket(trades, start_balance)
    overall.update({
        "kul_trade": len(trades) + (1 if open_trade else 0),
        "khuli_trade": ({"symbol": open_trade.get("symbol"),
                         "direction": open_trade.get("direction")}
                        if isinstance(open_trade, dict) else None),
        "balance": _float(portfolio.get("balance")),
        "start_balance": start_balance,
    })
    muddat = {}
    for key, label, span in WINDOWS:
        since = now - span
        bucket = _bucket([t for t in trades if t["exit_at"] >= since],
                         start_balance)
        coverage = ("poori_muddat" if started and started <= since
                    else "data_muddat_se_kam")
        bucket.update({
            "label": label,
            "since_pkt": since.isoformat(),
            "coverage": coverage,
            "portfolio_umar_din": (
                _round((now - started).total_seconds() / 86400, 2)
                if started else None),
        })
        muddat[key] = bucket
    return {
        "paper_only": True,
        "warning": ("Sirf farzi paisa, asal paisa/login/order kabhi "
                    "nahi. Munafa zamanat nahi."),
        "chief_hadaf": ("Kharch ke baad musbat expectancy aur "
                        "capital munafe mein; trade count sirf "
                        "hisaab ke liye, hadaf nahi."),
        "updated_at_pkt": now.isoformat(),
        "portfolio_started_at_pkt": (started.isoformat()
                                     if started else None),
        "kul": overall,
        "muddat_war": muddat,
        "kharab_record": kharab,
        "note": ("Win/lose % band trades par hai; khuli trade kul "
                 "total mein hai magar % mein nahi. Muddat rolling "
                 "hai, exit waqt PKT se. Coverage "
                 "data_muddat_se_kam ho to portfolio us muddat se "
                 "naya hai, purana andaza nahi banaya gaya."),
    }


def load_portfolio(path: Path | None = None) -> dict:
    target = Path(path) if path else portfolio_path()
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def write_snapshot(now: datetime | None = None,
                   source: Path | None = None,
                   target: Path | None = None) -> dict:
    report = build_report(load_portfolio(source), now=now)
    dest = Path(target) if target else snapshot_path()
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(f".{dest.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(report, ensure_ascii=False, indent=1)
                   + "\n", encoding="utf-8")
    os.replace(tmp, dest)
    return report


def _nishan(band: int) -> str:
    from .sample_confidence import confidence_label
    return confidence_label(band)


def _fmt(value, digits=4, sign=False):
    if value is None:
        return "—"
    return f"{value:+.{digits}f}" if sign else f"{value:.{digits}f}"


def report_lines(report: dict) -> list[str]:
    k = report["kul"]
    lines = [
        "Chief report — $1000 farzi portfolio (sirf hisaab, "
        "ginti hadaf nahi):",
        (f"Kul trade {k['kul_trade']} (band {k['band_trade']}, "
         f"khuli {1 if k['khuli_trade'] else 0}) · "
         f"win {k['win']} · lose {k['lose']} · "
         f"breakeven {k['breakeven']}"),
        (f"Win % overall {_fmt(k['win_pct'], 2)} · "
         f"Lose % overall {_fmt(k['lose_pct'], 2)}"),
        (f"Balance {_fmt(k['balance'])} · net "
         f"{_fmt(k['net_pnl'], sign=True)} · gross "
         f"{_fmt(k['gross_pnl'], sign=True)} · kharch "
         f"{_fmt(k['costs'])}"),
        (f"Expectancy kharch ke baad {_fmt(k['expectancy'], sign=True)}"
         f" har band trade ({_nishan(k['band_trade'])})"
         f" · profit factor "
         f"{_fmt(k['profit_factor'], 4)} · capital return "
         f"{_fmt(k['capital_return_pct'], sign=True)}%"),
        "Muddat-war majmooi faida/nuqsan:",
    ]
    for key, _label, _span in WINDOWS:
        b = report["muddat_war"][key]
        lines.append(
            f"{b['label']}: band {b['band_trade']} · win {b['win']} "
            f"({_fmt(b['win_pct'], 2)}%) · lose {b['lose']} "
            f"({_fmt(b['lose_pct'], 2)}%) · net "
            f"{_fmt(b['net_pnl'], sign=True)} ({b['faida_ya_nuqsan']})"
            f" · expectancy {_fmt(b['expectancy'], sign=True)}"
            f" ({_nishan(b['band_trade'])}) · "
            f"return {_fmt(b['capital_return_pct'], sign=True)}% · "
            f"{b['coverage']}")
    if report["kharab_record"]:
        lines.append(
            f"Kharab/missing record {report['kharab_record']} "
            "ginti se bahar (andaza nahi).")
    return lines
