"""Volume baseline (rvol denominator) audit — sirf capture.

Chief/Gemini HAAN 2027-01-02 15:01 PKT: har cohort check par
volume ratio ke saath baseline window ki asal volume aur window
size usi waqt log ho, taake volume>=3 gate ka denominator ghalat
honay ka saboot jama ho. Denominator memory mein pehle se hai,
is liye extra API call nahi, 120s latency par asar nahi, live
gate bilkul nahi badalta. Summary aggregated hai, raw rows nahi.

Core + 5 enhancements:
1. Denominator flags: window adhoora, baseline sifar, baseline
   median se bohat oopar (spike-dominated mean)
2. Rvol dobara hisaab jaanch (current/baseline vs record rvol)
3. Baseline median par farzi rvol — mean denominator kitna
   farq dalta hai, sirf shadow hisaab
4. Timeframe-wise aggregated summary + gate-pass hissa
5. Dedupe (symbol+timeframe+candle), sample warning
"""
from __future__ import annotations
import json, os, statistics
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from .six_diary_pack import REPO_ROOT, _num, _r

PKT = timezone(timedelta(hours=5))
GATE = 3.0

def events_path(root=None):
    o = os.environ.get("PAPER_VOLUME_BASELINE_EVENTS")
    if o: return Path(o)
    return (Path(root) if root else REPO_ROOT) / "data" / "volume_baseline_events.jsonl"

def build_event(*, symbol, timeframe_minutes, candle_open_time_ms,
                indicator, signal_hui=False, at=None):
    ind = indicator or {}
    cur, base = _num(ind.get("volume_current")), _num(ind.get("volume_baseline"))
    med, mx = _num(ind.get("volume_baseline_median")), _num(ind.get("volume_baseline_max"))
    rvol, window = _num(ind.get("volume_ratio")), ind.get("volume_baseline_window")
    zero = ind.get("volume_baseline_zero")
    recomputed = cur / base if cur is not None and base else None
    median_rvol = cur / med if cur is not None and med else None
    flags = []
    if window != 20: flags.append("window_adhoora")
    if base is not None and base <= 0: flags.append("baseline_sifar")
    if zero: flags.append("baseline_zero_candles")
    if base and med and base > 2 * med: flags.append("mean_spike_dominated")
    if rvol is not None and recomputed is not None and abs(rvol - recomputed) > 0.01:
        flags.append("rvol_hisaab_farq")
    return {
        "kind": "volume_baseline_audit", "paper_only": True,
        "dedupe_key": "|".join(str(x) for x in (str(symbol).upper(), timeframe_minutes, candle_open_time_ms)),
        "at_pkt": (at or datetime.now(PKT)).astimezone(PKT).isoformat(),
        "symbol": str(symbol).upper(), "timeframe_minutes": timeframe_minutes,
        "candle_open_time_ms": candle_open_time_ms, "signal_hui": bool(signal_hui),
        "volume_current": cur, "volume_baseline": base,
        "volume_baseline_window": window, "volume_baseline_median": med,
        "volume_baseline_max": mx, "volume_baseline_zero": zero,
        "volume_ratio": rvol, "rvol_recomputed": _r(recomputed, 6),
        "rvol_median_baseline_shadow": _r(median_rvol, 6),
        "gate_hadd": GATE, "gate_pass": (rvol is not None and rvol >= GATE),
        "median_shadow_gate_pass": (median_rvol is not None and median_rvol >= GATE),
        "flags": flags,
    }

def record_event(event, root=None):
    try:
        existing, _ = read_events(root)
        if event.get("dedupe_key") in {e.get("dedupe_key") for e in existing}: return False
        path = events_path(root); path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(event, ensure_ascii=False) + "\n")
        return True
    except Exception:
        return False

def read_events(root=None):
    rows, kharab, seen = [], 0, set()
    try: lines = events_path(root).read_text(encoding="utf-8").splitlines()
    except OSError: return rows, kharab
    for line in lines:
        if not line.strip(): continue
        try: ev = json.loads(line)
        except json.JSONDecodeError: kharab += 1; continue
        if not isinstance(ev, dict): kharab += 1; continue
        k = ev.get("dedupe_key")
        if k and k in seen: continue
        if k: seen.add(k)
        rows.append(ev)
    return rows, kharab

def _agg(vals):
    vals = [v for v in vals if v is not None]
    return {"ginti": len(vals), "ausat": _r(statistics.fmean(vals),4) if vals else None,
            "median": _r(statistics.median(vals),4) if vals else None,
            "sab_zyada": _r(max(vals),4) if vals else None,
            "sab_kam": _r(min(vals),4) if vals else None}

def _summary(events):
    n = len(events)
    flags = defaultdict(int)
    for e in events:
        for f in e.get("flags") or []: flags[f] += 1
    passed = sum(bool(e.get("gate_pass")) for e in events)
    med_pass = sum(bool(e.get("median_shadow_gate_pass")) for e in events)
    return {"kul_check": n, "signal_check": sum(bool(e.get("signal_hui")) for e in events),
        "gate_pass": passed, "gate_pass_pct": _r(passed/n*100,2) if n else None,
        "median_shadow_gate_pass": med_pass,
        "median_shadow_gate_pass_pct": _r(med_pass/n*100,2) if n else None,
        "rvol": _agg([_num(e.get("volume_ratio")) for e in events]),
        "baseline_window": _agg([_num(e.get("volume_baseline_window")) for e in events]),
        "baseline_mean_median_ratio": _agg([
            _num(e.get("volume_baseline"))/_num(e.get("volume_baseline_median"))
            for e in events if _num(e.get("volume_baseline")) and _num(e.get("volume_baseline_median"))]),
        "flags": dict(sorted(flags.items()))}

def build_report(root=None, now=None):
    now = (now or datetime.now(PKT)).astimezone(PKT)
    events, kharab = read_events(root)
    by_tf = {}
    for tf in sorted({str(e.get("timeframe_minutes")) for e in events}):
        by_tf[tf] = _summary([e for e in events if str(e.get("timeframe_minutes")) == tf])
    report = {"paper_only": True,
        "warning": "Sirf farzi paisa, asal paisa/login/order kabhi nahi.",
        "chief_faisla": "2027-01-02 15:01 PKT Gemini HAAN: rvol denominator audit capture, sirf log, gate nahi badla.",
        "updated_at_pkt": now.isoformat(), "kharab_satar": kharab,
        "aggregated": _summary(events), "timeframe_wise": by_tf,
        "halat": "sample_chhota_saboot_nahi" if len(events) < 100 else "sample_100_plus",
        "note": "Baseline pichli 20 band candles ki ausat volume hai (current candle shamil nahi). Median-baseline sirf shadow hisaab hai, live gate mean denominator par hi hai. Denominator par dawa baray sample ke baad."}
    report["dashboard_lines"] = report_lines(report)
    return report

def write_snapshot(now=None, root=None):
    base = Path(root) if root else REPO_ROOT
    report = build_report(base, now=now)
    dest_dir = base / "docs" / "library"; dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / "volume-baseline-audit.json"
    tmp = dest.with_name(f".{dest.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, dest)
    return report

def _fmt(v, d=4):
    return "—" if v is None else f"{v:.{d}f}"

def report_lines(report):
    a = report["aggregated"]
    lines = [f"Volume baseline audit: kul check {a['kul_check']} · gate-pass {a['gate_pass']} "
             f"({_fmt(a['gate_pass_pct'],2)}%) · median-shadow pass {a['median_shadow_gate_pass']} "
             f"({_fmt(a['median_shadow_gate_pass_pct'],2)}%) · rvol ausat {_fmt(a['rvol']['ausat'],3)} "
             f"median {_fmt(a['rvol']['median'],3)} · {report['halat']}",
             f"Baseline window ausat {_fmt(a['baseline_window']['ausat'],1)} · mean/median ausat "
             f"{_fmt(a['baseline_mean_median_ratio']['ausat'],3)} · flags {a['flags'] or 'koi nahi'}"]
    for tf, s in report["timeframe_wise"].items():
        lines.append(f"  {tf}m: check {s['kul_check']} · gate-pass {_fmt(s['gate_pass_pct'],2)}% · "
                     f"median-shadow {_fmt(s['median_shadow_gate_pass_pct'],2)}% · rvol median {_fmt(s['rvol']['median'],3)}")
    return lines
