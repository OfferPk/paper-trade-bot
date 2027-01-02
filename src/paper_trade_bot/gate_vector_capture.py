"""Tamam-gates ek-saath pass/fail vector capture — sirf saboot.

Chief/Gemini HAAN 2027-01-02 16:01 PKT: har cohort check par
sirf pehle rukne walay gate ki bajaye tamam gates (volume,
trend, EMA200 taraf, pullback, reclaim, anti-chase, RSI,
cost cap) ka pass/fail ek saath aggregated summary mein log
ho. Rukawat: volume>=3 par 20/20 rukne se baqi gates pass
thay ya fail ye saboot chhup jata hai, market haalat baad
mein ledger se nahi nikal sakti.

Bot Manager shartein: extra API call nahi (candidate_
diagnostics pehle se memory mein hai, wohi reuse), missing/
NaN checks alag ginay jatay hain, 15:01 rvol baseline audit
ke saath jor kar chalta hai, sirf aggregated summary, live
short-circuit rule bilkul nahi badalta, QAIDA-TABDEELI NONE.

Core + 5 enhancements:
1. Har gate pass/fail/missing alag + known par pass %
2. Failed-gate ginti taqseem (0..8), near-miss (sirf 1 fail),
   tamam-pass ginti
3. Volume-fail subset mein baqi gates ki pass sharah — woh
   chhupa saboot jo short-circuit kabhi nahi dikhata;
   volume-pass subset bhi alag
4. Direction-wise (long/short) aur timeframe-wise aggregated
5. Pehla-fail (short-circuit) banam tamam-fail muqabla:
   kitne fail short-circuit mein chhup jatay hain; dedupe
   (symbol+timeframe+candle) + sample warning
"""
from __future__ import annotations
import json, math, os
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from .reset import GATE_LABELS
from .six_diary_pack import REPO_ROOT, _r

PKT = timezone(timedelta(hours=5))
GATES = ("volume", "trend", "price_vs_ema200", "pullback_touch",
         "reclaim", "anti_chase", "rsi", "cost_cap")

def events_path(root=None):
    o = os.environ.get("PAPER_GATE_VECTOR_EVENTS")
    if o: return Path(o)
    return (Path(root) if root else REPO_ROOT) / "data" / "gate_vector_events.jsonl"

def _bad(v):
    return v is None or (isinstance(v, float) and not math.isfinite(v))

def _missing_gates(indicator):
    """Indicator missing/NaN ho to mutaliqa gate missing, pass nahi."""
    ind = indicator or {}
    missing = set()
    if _bad(ind.get("volume_ratio")): missing.add("volume")
    if _bad(ind.get("ema50")) or _bad(ind.get("ema200")):
        missing.update(("trend", "price_vs_ema200"))
    if _bad(ind.get("ema20")):
        missing.update(("pullback_touch", "reclaim", "anti_chase"))
    if _bad(ind.get("atr")):
        missing.update(("anti_chase", "cost_cap"))
    if _bad(ind.get("rsi")): missing.add("rsi")
    return missing

def build_event(*, symbol, timeframe_minutes, candle_open_time_ms,
                candidates, indicator=None, signal_hui=False, at=None):
    missing = _missing_gates(indicator)
    directions = []
    for cand in candidates or []:
        failed = list(cand.get("failed_gates") or [])
        if "data_not_ready" in failed:
            vector = {g: "missing" for g in GATES}
            data_ready = False
        else:
            vector = {g: ("missing" if g in missing
                          else "fail" if g in failed else "pass")
                      for g in GATES}
            data_ready = True
        directions.append({
            "direction": cand.get("direction"),
            "data_ready": data_ready, "vector": vector,
            "failed_gates": [g for g in GATES if vector[g] == "fail"],
            "missing_gates": [g for g in GATES if vector[g] == "missing"],
            "failed_count": sum(vector[g] == "fail" for g in GATES),
            "volume_ratio": cand.get("volume_ratio"),
            "rsi": cand.get("rsi")})
    return {
        "kind": "gate_vector_capture", "paper_only": True,
        "dedupe_key": "|".join(str(x) for x in (
            str(symbol).upper(), timeframe_minutes, candle_open_time_ms)),
        "at_pkt": (at or datetime.now(PKT)).astimezone(PKT).isoformat(),
        "symbol": str(symbol).upper(),
        "timeframe_minutes": timeframe_minutes,
        "candle_open_time_ms": candle_open_time_ms,
        "signal_hui": bool(signal_hui), "directions": directions}

def record_event(event, root=None):
    try:
        existing, _ = read_events(root)
        if event.get("dedupe_key") in {e.get("dedupe_key") for e in existing}:
            return False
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

def _dirs(events):
    return [d for e in events for d in (e.get("directions") or [])
            if isinstance(d, dict)]

def _gate_agg(dirs):
    out = {}
    for g in GATES:
        vals = [(d.get("vector") or {}).get(g) for d in dirs]
        p, f, m = vals.count("pass"), vals.count("fail"), vals.count("missing")
        out[g] = {"label": GATE_LABELS.get(g, g), "pass": p, "fail": f,
                  "missing": m,
                  "pass_pct_known": _r(p / (p + f) * 100, 2) if p + f else None}
    return out

def _summary(events):
    dirs = _dirs(events)
    failed_dist = Counter(d.get("failed_count") for d in dirs
                          if isinstance(d.get("failed_count"), int))
    vol_fail = [d for d in dirs if (d.get("vector") or {}).get("volume") == "fail"]
    vol_pass = [d for d in dirs if (d.get("vector") or {}).get("volume") == "pass"]
    # Short-circuit pehla fail hi dikhata hai; baqi fail chhup jatay hain.
    kul_fail = sum(d.get("failed_count") or 0 for d in dirs)
    pehla_fail = sum(1 for d in dirs if (d.get("failed_count") or 0) > 0)
    return {
        "kul_check": len(events), "direction_check": len(dirs),
        "signal_check": sum(bool(e.get("signal_hui")) for e in events),
        "data_not_ready": sum(1 for d in dirs if not d.get("data_ready")),
        "gates": _gate_agg(dirs),
        "failed_count_taqseem": {str(k): failed_dist.get(k, 0)
                                 for k in range(len(GATES) + 1)},
        "near_miss_sirf_1_fail": failed_dist.get(1, 0),
        "tamam_pass": failed_dist.get(0, 0),
        "volume_fail_subset": {"direction_check": len(vol_fail),
                               "gates": _gate_agg(vol_fail)},
        "volume_pass_subset": {"direction_check": len(vol_pass),
                               "gates": _gate_agg(vol_pass)},
        "short_circuit_muqaabla": {
            "kul_fail": kul_fail, "pehla_fail_dikhta": pehla_fail,
            "chhupay_fail": kul_fail - pehla_fail}}

def build_report(root=None, now=None):
    now = (now or datetime.now(PKT)).astimezone(PKT)
    events, kharab = read_events(root)
    by_tf, by_dir = {}, {}
    for tf in sorted({str(e.get("timeframe_minutes")) for e in events}):
        by_tf[tf] = _summary([e for e in events
                              if str(e.get("timeframe_minutes")) == tf])
    for name in ("long", "short"):
        sub = []
        for e in events:
            ds = [d for d in (e.get("directions") or [])
                  if d.get("direction") == name]
            if ds: sub.append({**e, "directions": ds})
        by_dir[name] = _summary(sub)
    report = {"paper_only": True,
        "warning": "Sirf farzi paisa, asal paisa/login/order kabhi nahi.",
        "chief_faisla": "2027-01-02 16:01 PKT Gemini HAAN: tamam-gates "
                        "pass/fail vector capture, sirf aggregated saboot, "
                        "QAIDA-TABDEELI NONE.",
        "updated_at_pkt": now.isoformat(), "kharab_satar": kharab,
        "aggregated": _summary(events), "timeframe_wise": by_tf,
        "direction_wise": by_dir,
        "halat": "sample_chhota_saboot_nahi" if len(events) < 100
                 else "sample_100_plus",
        "note": "Vector candidate_diagnostics se hai jo tamam gates "
                "parkhta hai; live signal short-circuit raastay se hi "
                "banta hai, qaida nahi badla. Missing/NaN alag gina "
                "jata hai, pass kabhi nahi. Gate par dawa baray "
                "sample ke baad."}
    report["dashboard_lines"] = report_lines(report)
    return report

def write_snapshot(now=None, root=None):
    base = Path(root) if root else REPO_ROOT
    report = build_report(base, now=now)
    dest_dir = base / "docs" / "library"; dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / "gate-vector-capture.json"
    tmp = dest.with_name(f".{dest.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n",
                   encoding="utf-8")
    os.replace(tmp, dest)
    return report

def _fmt(v, d=2):
    return "—" if v is None else f"{v:.{d}f}"

def report_lines(report):
    a = report["aggregated"]
    gate_bits = " · ".join(
        f"{a['gates'][g]['label']} pass {_fmt(a['gates'][g]['pass_pct_known'])}%"
        f" (fail {a['gates'][g]['fail']}, missing {a['gates'][g]['missing']})"
        for g in GATES)
    vf = a["volume_fail_subset"]
    hidden_bits = " · ".join(
        f"{vf['gates'][g]['label']} {_fmt(vf['gates'][g]['pass_pct_known'])}%"
        for g in GATES if g != "volume")
    sc = a["short_circuit_muqaabla"]
    return [
        f"Gate vector: kul check {a['kul_check']} · direction-check "
        f"{a['direction_check']} · tamam-pass {a['tamam_pass']} · "
        f"near-miss(1 fail) {a['near_miss_sirf_1_fail']} · "
        f"data_not_ready {a['data_not_ready']} · {report['halat']}",
        f"Har gate pass%: {gate_bits}",
        f"Volume-fail ({vf['direction_check']}) mein baqi gates pass%: "
        f"{hidden_bits}",
        f"Short-circuit mein chhupay fail {sc['chhupay_fail']} "
        f"(kul fail {sc['kul_fail']}, pehla fail {sc['pehla_fail_dikhta']}) · "
        f"failed-count taqseem {a['failed_count_taqseem']}"]
