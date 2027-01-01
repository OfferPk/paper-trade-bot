"""Sample-size confidence nishan — sirf report.

Chief hukm 2027-01-01 16:16 PKT (16:01 hourly idea, sirf Bot wala;
ISP aur Business skip): har expectancy ke saath band trade ginti,
aur band 30 se kam ho to "sample chhota, natija pakka nahi"
warning, taake 1-2 jeet ko kamyabi samajhne ki ghalti na ho.

Core: $1000 portfolio aur cohort 15m/30m/60m + majmooi, har hisse
ki expectancy (kharch ke baad net / band) band ginti ke saath,
band < 30 par warning lazmi.

Enhancements:
1. Confidence darja: 0 data nahi, 1-9 bohat chhota, 10-29 chhota,
   30-99 ibtidai, 100+ behtar — 100+ par bhi zamanat nahi.
2. 30 band tak kitni baqi aur progress %.
3. Win % ka Wilson 95% interval — chhota sample, chaura interval.
4. Expectancy ka 95% interval (ausat +- 1.96*SE), band >= 2 par;
   interval sifar ko chhoota ho to edge pakka nahi, saaf label.
5. Kharab record ginti, atomic snapshot; fail ho to lagatar scan
   kabhi nahi rukta.

Koi gate, entry, exit, sizing ya risk qaida nahi badalta. Sirf
farzi paisa; asal paisa/login/order ka koi rasta yahan nahi.
"""
from __future__ import annotations

import json
import math
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

PKT = timezone(timedelta(hours=5))
REPO_ROOT = Path(__file__).resolve().parents[2]
COHORT_KEYS = ("15m", "30m", "60m")
SAMPLE_HADD = 30
WARNING = "sample chhota, natija pakka nahi"


def portfolio_path() -> Path:
    override = os.environ.get("PAPER_SAMPLE_PORTFOLIO_SOURCE")
    if override:
        return Path(override)
    return REPO_ROOT / "docs" / "library" / "portfolio.json"


def cohorts_path() -> Path:
    override = os.environ.get("PAPER_SAMPLE_COHORTS_SOURCE")
    if override:
        return Path(override)
    return REPO_ROOT / "data" / "cohorts.json"


def snapshot_path() -> Path:
    override = os.environ.get("PAPER_SAMPLE_SNAPSHOT")
    if override:
        return Path(override)
    return REPO_ROOT / "docs" / "library" / "sample-confidence.json"


def _float(value):
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _round(value, digits=6):
    return None if value is None else round(value, digits)


def confidence_darja(band: int) -> str:
    if band <= 0:
        return "data_nahi"
    if band < 10:
        return "bohat_chhota"
    if band < SAMPLE_HADD:
        return "chhota"
    if band < 100:
        return "ibtidai"
    return "behtar_zamanat_nahi"


def confidence_label(band: int) -> str:
    """Har expectancy ke saath lagne wala nishan."""
    if band < SAMPLE_HADD:
        return f"band {band} · {WARNING}"
    return f"band {band} · sample {confidence_darja(band)}"


def _wilson(win: int, band: int):
    if band <= 0:
        return None, None
    z = 1.96
    p = win / band
    denom = 1 + z * z / band
    centre = (p + z * z / (2 * band)) / denom
    half = z * math.sqrt(p * (1 - p) / band
                         + z * z / (4 * band * band)) / denom
    return (_round(100 * max(0.0, centre - half), 2),
            _round(100 * min(1.0, centre + half), 2))


def _section(raw_list) -> tuple[dict, int]:
    pnls, win, lose, breakeven, kharab = [], 0, 0, 0, 0
    for raw in raw_list or []:
        if not isinstance(raw, dict):
            kharab += 1
            continue
        pnl = _float(raw.get("pnl"))
        if pnl is None:
            kharab += 1
            continue
        outcome = str(raw.get("outcome") or "").lower()
        if outcome not in ("win", "lose", "breakeven"):
            outcome = ("win" if pnl > 0 else
                       "lose" if pnl < 0 else "breakeven")
        pnls.append(pnl)
        win += outcome == "win"
        lose += outcome == "lose"
        breakeven += outcome == "breakeven"
    band = len(pnls)
    net = sum(pnls)
    expectancy = net / band if band else None
    se = ci_low = ci_high = None
    if band >= 2:
        var = sum((p - expectancy) ** 2 for p in pnls) / (band - 1)
        se = math.sqrt(var / band)
        ci_low = expectancy - 1.96 * se
        ci_high = expectancy + 1.96 * se
    edge = ("data_nahi" if band == 0 else
            "sample_chhota_edge_pakka_nahi" if band < SAMPLE_HADD else
            "interval_sifar_chhoota_edge_pakka_nahi"
            if ci_low is not None and ci_low <= 0 <= ci_high else
            "musbat_ishara" if expectancy > 0 else
            "manfi_ishara" if expectancy < 0 else "barabar")
    w_low, w_high = _wilson(win, band)
    return {
        "band_trade": band,
        "win": win,
        "lose": lose,
        "breakeven": breakeven,
        "win_pct": _round(100.0 * win / band, 2) if band else None,
        "lose_pct": _round(100.0 * lose / band, 2) if band else None,
        "win_pct_wilson95_low": w_low,
        "win_pct_wilson95_high": w_high,
        "net_pnl": _round(net),
        "expectancy": _round(expectancy),
        "expectancy_se": _round(se),
        "expectancy_ci95_low": _round(ci_low),
        "expectancy_ci95_high": _round(ci_high),
        "confidence_darja": confidence_darja(band),
        "warning": WARNING if band < SAMPLE_HADD else None,
        "nishan": confidence_label(band),
        "sample_hadd": SAMPLE_HADD,
        "hadd_tak_baqi": max(0, SAMPLE_HADD - band),
        "hadd_progress_pct": _round(
            100.0 * min(band, SAMPLE_HADD) / SAMPLE_HADD, 2),
        "edge_halat": edge,
    }, kharab


def build_report(portfolio: dict, cohorts: dict,
                 now: datetime | None = None) -> dict:
    now = (now or datetime.now(PKT)).astimezone(PKT)
    portfolio_section, kharab = _section(
        portfolio.get("closed_trades"))
    cohort_data = cohorts.get("cohorts") or {}
    cohort_wise, majmooi_raw = {}, []
    for key in COHORT_KEYS:
        raw = (cohort_data.get(key) or {}).get("closed_trades")
        cohort_wise[key], bad = _section(raw)
        kharab += bad
        majmooi_raw.extend(raw or [])
    cohort_majmooi, _ = _section(majmooi_raw)
    return {
        "paper_only": True,
        "warning": ("Sirf farzi paisa, asal paisa/login/order kabhi "
                    "nahi. Munafa zamanat nahi."),
        "chief_hadaf": ("Kharch ke baad musbat expectancy aur "
                        "capital munafe mein; ginti sirf hisaab, "
                        "sample chhota ho to natija pakka nahi."),
        "updated_at_pkt": now.isoformat(),
        "sample_hadd": SAMPLE_HADD,
        "portfolio_1000": portfolio_section,
        "cohort_majmooi": cohort_majmooi,
        "cohort_wise": cohort_wise,
        "kharab_record": kharab,
        "note": (f"Band {SAMPLE_HADD} se kam ho to har expectancy "
                 f"ke saath '{WARNING}' warning lazmi hai. "
                 "Wilson/CI interval andaza hai, zamanat nahi; "
                 "100+ band par bhi munafa pakka nahi."),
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
    report = build_report(
        _load(Path(portfolio_source) if portfolio_source
              else portfolio_path()),
        _load(Path(cohorts_source) if cohorts_source
              else cohorts_path()),
        now=now)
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
    ci = (f" · expectancy CI95 [{_fmt(b['expectancy_ci95_low'], sign=True)}, "
          f"{_fmt(b['expectancy_ci95_high'], sign=True)}]"
          if b["expectancy_ci95_low"] is not None else "")
    wilson = (f" · win% Wilson95 [{_fmt(b['win_pct_wilson95_low'], 2)}, "
              f"{_fmt(b['win_pct_wilson95_high'], 2)}]"
              if b["win_pct_wilson95_low"] is not None else "")
    return (f"{label}: expectancy {_fmt(b['expectancy'], sign=True)} "
            f"({b['nishan']}) · win {b['win']} "
            f"({_fmt(b['win_pct'], 2)}%) · lose {b['lose']} "
            f"({_fmt(b['lose_pct'], 2)}%) · net "
            f"{_fmt(b['net_pnl'], sign=True)} · darja "
            f"{b['confidence_darja']} · hadd tak baqi "
            f"{b['hadd_tak_baqi']} ({_fmt(b['hadd_progress_pct'], 2)}%)"
            f"{wilson}{ci} · {b['edge_halat']}")


def report_lines(report: dict) -> list[str]:
    lines = [
        "Chief sample-size confidence nishan (sirf report, "
        "qaida nahi badalta):",
        _line("$1000 Portfolio", report["portfolio_1000"]),
        _line("Cohort Majmooi", report["cohort_majmooi"]),
    ]
    for key in COHORT_KEYS:
        lines.append(_line(f"Cohort {key}",
                           report["cohort_wise"][key]))
    if report["kharab_record"]:
        lines.append(
            f"Kharab/missing record {report['kharab_record']} "
            "ginti se bahar (andaza nahi).")
    lines.append(report["note"])
    return lines
