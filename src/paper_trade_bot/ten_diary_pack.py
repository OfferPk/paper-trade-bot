"""Gemini HAAN 10 diary pack — sirf report, qaida kabhi nahi.

Chief hukm 2027-01-02: baqi 19 Bot ideas par Gemini HAAN walay
implement, NA skip. HAAN 10 (kuch jama): 11 expectancy-after-
costs, 25 cost-share, A missed-slot, 15 entry slippage,
B/20 funding log, 19 ek-waqt exposure, 12 signal-time spread
(22 jama), 13 duration vs net (23 jama), 18 stop-distance
(6-pack No.3 stop-faasa mein jama, raw stop% yahan bhi save).
NA skip: 14,16,17,21,24,C,D — repeat nahi.

Sab sirf report/diary, paper/farzi hi, asal paisa/login/order
kabhi nahi. Gate/volume>=3/120s/size/entry/exit nahi badalta.
Jo record mein nahi woh maloom_nahi, andaza estimate flag ke
baghair nahi. Diary fail ho to scan nahi rukta (snapshot
best-effort continuous scan se).
"""
from __future__ import annotations

import json
import os
import statistics
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .sample_confidence import WARNING, confidence_label
from .six_diary_pack import (REPO_ROOT, _num, _parse_time, _r,
                             _read_json, _stats, collect_trades,
                             stop_faasa_report)

PKT = timezone(timedelta(hours=5))
SNAPSHOTS = {
    "expectancy_costs": "expectancy-after-costs-diary.json",
    "cost_share": "cost-share-diary.json",
    "missed_slot": "missed-slot-diary.json",
    "entry_slippage": "entry-slippage-diary.json",
    "funding": "funding-diary.json",
    "exposure": "exposure-diary.json",
    "signal_spread": "signal-spread-diary.json",
    "duration_net": "duration-net-diary.json",
}
FUNDING_ESTIMATE_RATE_8H = 0.0001  # 0.01%/8h, sirf andaza label
# 21:01 HAAN funding accrual: mojooda funding diary mein hi
# merge, alag pipeline nahi. Settlement (8h boundary 05/13/21
# PKT) aur interim estimate hamesha alag — double-count nahi.
FUNDING_ACCRUAL_EVENTS = "funding_accrual_events.jsonl"
SETTLEMENT_HOURS_PKT = (5, 13, 21)
# 23:01 HAAN ek-simt exposure risk: mojooda exposure diary
# mein hi merge, alag pipeline nahi, extra API call zero.
EXPOSURE_RISK_EVENTS = "exposure_risk_events.jsonl"


def _agg(vals):
    vals = [v for v in vals if v is not None]
    return {"ginti": len(vals),
            "ausat": _r(statistics.fmean(vals), 4) if vals else None,
            "median": _r(statistics.median(vals), 4) if vals else None,
            "p95": _r(sorted(vals)[min(len(vals) - 1,
                                       int(0.95 * len(vals)))], 4)
            if vals else None,
            "sab_zyada": _r(max(vals), 4) if vals else None,
            "sab_kam": _r(min(vals), 4) if vals else None}


def _raw_ledgers(root):
    """Band + khuli trades raw fields ke saath (mirror nahi)."""
    base = Path(root) if root else REPO_ROOT
    data = base / "data"
    closed, opened = [], []

    def add(ledger, source, tf=None):
        if not isinstance(ledger, dict):
            return
        for t in ledger.get("closed_trades") or []:
            if isinstance(t, dict):
                closed.append({**t, "_source": source,
                               "_tf": t.get("timeframe_minutes", tf)})
        ot = ledger.get("open_trade")
        if isinstance(ot, dict):
            opened.append({**ot, "_source": source,
                           "_tf": ot.get("timeframe_minutes", tf)})

    add(_read_json(data / "challenge_10_to_100.json"),
        "challenge_10_to_100", 60)
    lev = _read_json(data / "leverage_experiment.json")
    for sleeve, ledger in (lev.get("sleeves") or {}).items():
        add(ledger, f"leverage_{sleeve}", 5)
    add(_read_json(data / "wallet_20.json"), "wallet_20", 5)
    cohorts = _read_json(data / "cohorts.json")
    for label, ledger in (cohorts.get("cohorts") or {}).items():
        add(ledger, f"cohort_{label}",
            {"15m": 15, "30m": 30, "60m": 60}.get(label))
    add(_read_json(data / "danger_skills.json"), "danger_skills")
    add(_read_json(data / "sympathy.json"), "sympathy")
    add(_read_json(data / "ledger.json"), "live_spot")
    add(_read_json(data / "paper_1000_to_10000.json"),
        "paper_1000_to_10000")
    return closed, opened


def _duration_minutes(t):
    v = _num(t.get("holding_minutes"))
    if v is not None:
        return v
    v = _num(t.get("hold_hours"))
    if v is not None:
        return v * 60.0
    start = _parse_time(t.get("opened_at") or t.get("opened_at_pkt"))
    end = _parse_time(t.get("exit_at") or t.get("closed_at"))
    if start and end and end >= start:
        return (end - start).total_seconds() / 60.0
    return None


def _funding_rate(t):
    for key in ("funding_rate", "entry_funding_rate"):
        v = _num(t.get(key))
        if v is not None:
            return v
    sig = t.get("signal")
    if isinstance(sig, dict):
        return _num(sig.get("funding_rate"))
    return None


# ------------------------------------------------ 11 + 25 expectancy/cost
def expectancy_costs_report(rows, now):
    by_source = defaultdict(list)
    by_day = defaultdict(list)
    for r in rows:
        by_source[r["source"]].append(r)
        when = _parse_time(r.get("opened_at"))
        by_day[when.strftime("%Y-%m-%d") if when
               else "maloom_nahi"].append(r)
    roz = [{"din": din, **_stats(by_day[din])}
           for din in sorted(by_day)]
    return {
        "kul": _stats(rows),
        "source_wise": {k: _stats(v)
                        for k, v in sorted(by_source.items())},
        "roz_ek_satar": roz[-14:],
        "aakhri_din": roz[-1] if roz else None,
        "note": ("Har cohort/source aur roz post-cost net/"
                 "expectancy ek satar; band 30 se kam natija "
                 "pakka nahi, qaida nahi badalta."),
    }


def cost_share_report(rows, now):
    def share(sub):
        gross = sum(r["gross_pnl"] for r in sub)
        costs = sum(r["costs"] for r in sub)
        parts = {}
        for field in ("fee", "slippage", "funding"):
            vals = [r[field] for r in sub if r[field] is not None]
            parts[field] = {
                "kul": _r(sum(vals)), "ginti": len(vals),
                "gross_hissa_pct": _r(100.0 * sum(vals) / abs(gross), 2)
                if gross else None}
        return {**_stats(sub), "hissay": parts,
                "kul_kharch_gross_hissa_pct":
                _r(100.0 * costs / abs(gross), 2) if gross else None}
    by_source = defaultdict(list)
    for r in rows:
        by_source[r["source"]].append(r)
    return {
        "kul": share(rows),
        "win": share([r for r in rows if r["outcome"] == "win"]),
        "lose": share([r for r in rows
                       if r["outcome"] in ("lose", "liquidation")]),
        "source_wise": {k: share(v)
                        for k, v in sorted(by_source.items())},
        "note": ("Fees/slippage/funding gross ka kitna feesad "
                 "kha gaya; hissa record se hi, scalar cost ka "
                 "hissa maloom_nahi. Qaida nahi badalta."),
    }


# ------------------------------------------------------- A missed-slot
def missed_slot_report(root, now):
    base = Path(root) if root else REPO_ROOT
    slots = _read_json(base / "data" / "scan_slots.json") \
        .get("slots") or {}
    rows = []
    for key, v in slots.items():
        if not isinstance(v, dict):
            continue
        start = _parse_time(v.get("slot_start_pkt"))
        claimed = _parse_time(v.get("claimed_at_pkt"))
        finished = _parse_time(v.get("finished_at_pkt"))
        lag = (claimed - start).total_seconds() \
            if start and claimed else None
        dur = (finished - claimed).total_seconds() \
            if claimed and finished else None
        rows.append({"slot": key, "command": v.get("command"),
                     "status": v.get("status"),
                     "slot_start_pkt": v.get("slot_start_pkt"),
                     "lag_seconds": _r(lag, 1),
                     "duration_seconds": _r(dur, 1),
                     "breach_120s": bool(lag is not None and lag > 120)})
    rows.sort(key=lambda r: str(r["slot_start_pkt"] or ""))
    # Cohort slot gaps: :01/:31 cadence se ghayb slot ginno.
    cohort = [r for r in rows if r["command"] == "cohort-scan"]
    starts = sorted(_parse_time(r["slot_start_pkt"])
                    for r in cohort
                    if _parse_time(r["slot_start_pkt"]))
    gaps = []
    for a, b in zip(starts, starts[1:]):
        mins = (b - a).total_seconds() / 60.0
        if mins > 31:
            gaps.append({"se": a.isoformat(), "tak": b.isoformat(),
                         "gap_minutes": _r(mins, 1),
                         "ghayb_slot_andaza": int(mins // 30) - 1})
    by_cmd = {}
    for cmd in sorted({str(r["command"]) for r in rows}):
        sub = [r for r in rows if r["command"] == cmd]
        by_cmd[cmd] = {
            "slot": len(sub),
            "completed": sum(r["status"] == "completed" for r in sub),
            "failed": sum(r["status"] == "failed" for r in sub),
            "claimed_adhoora": sum(r["status"] == "claimed"
                                   for r in sub),
            "breach_120s": sum(r["breach_120s"] for r in sub),
            "lag_seconds": _agg([r["lag_seconds"] for r in sub]),
            "duration_seconds": _agg(
                [r["duration_seconds"] for r in sub])}
    return {
        "kul_slot": len(rows), "command_wise": by_cmd,
        "breach_120s_kul": sum(r["breach_120s"] for r in rows),
        "cohort_gap": gaps[-10:], "cohort_gap_kul": len(gaps),
        "aakhri_slot": rows[-10:],
        "wajah_nishan": ("status/lag/gap record se; wajah ka "
                         "andaza nahi — failed/claimed/gap alag "
                         "nishan ke saath."),
        "note": ("Missed/late slot, 120s breach aur jitter/gap "
                 "record; 120s hadd nahi badli, sirf diary hai."),
    }


# ------------------------------------------- 15 entry slippage (alag)
def entry_slippage_report(root, now):
    base = Path(root) if root else REPO_ROOT
    path = base / "data" / "slippage_diary_events.jsonl"
    rows, kharab, seen = [], 0, set()
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        lines = []
    for line in lines:
        if not line.strip():
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            kharab += 1
            continue
        key = ev.get("dedupe_key")
        if key in seen:
            continue
        seen.add(key)
        rows.append(ev)
    adverse = [r for r in rows if (_num(r.get("adverse_bps")) or 0) > 0]
    favourable = [r for r in rows
                  if (_num(r.get("adverse_bps")) or 0) < 0]
    by_source = {}
    for src in sorted({str(r.get("source")) for r in rows}):
        sub = [r for r in rows if r.get("source") == src]
        by_source[src] = {
            "signal": len(sub),
            "adverse_bps": _agg([_num(r.get("adverse_bps"))
                                 for r in sub]),
            "edge_khaya_r": _agg([_num(r.get("edge_khaya_r"))
                                  for r in sub])}
    return {
        "kul_signal": len(rows), "adverse": len(adverse),
        "favourable": len(favourable),
        "adverse_bps": _agg([_num(r.get("adverse_bps"))
                             for r in rows]),
        "farq_bps": _agg([_num(r.get("farq_bps")) for r in rows]),
        "edge_khaya_r": _agg([_num(r.get("edge_khaya_r"))
                              for r in rows]),
        "signal_age_seconds": _agg(
            [_num(r.get("signal_age_seconds")) for r in rows]),
        "delay_bucket": {
            b: len([r for r in rows if r.get("delay_bucket") == b])
            for b in ("on_time", "delayed")},
        "source_wise": by_source, "kharab_satar": kharab,
        "aakhri_signal": [
            {k: r.get(k) for k in
             ("at_pkt", "source", "symbol", "direction",
              "candle_close", "live_price", "adverse_bps",
              "edge_khaya_r", "signal_age_seconds")}
            for r in rows[-10:]],
        "note": ("Signal candle close aur asal live fill qeemat "
                 "farq alag diary; purani slippage diary se "
                 "record jama, qaida nahi badalta."),
    }


# ------------------------------------------------ B/20 funding log

def _trade_key(t):
    return "|".join(str(x) for x in (
        t.get("_source"), t.get("symbol"), t.get("direction"),
        t.get("opened_at") or t.get("opened_at_pkt")))


def _settlement_boundaries(start, now):
    out, day = [], start.date() - timedelta(days=1)
    while day <= now.date():
        for h in SETTLEMENT_HOURS_PKT:
            b = datetime(day.year, day.month, day.day, h,
                         tzinfo=PKT)
            if start < b <= now:
                out.append(b)
        day += timedelta(days=1)
    return out


def _read_accrual_events(root):
    base = Path(root) if root else REPO_ROOT
    rows, kharab = [], 0
    try:
        lines = (base / "data" / FUNDING_ACCRUAL_EVENTS) \
            .read_text(encoding="utf-8").splitlines()
    except OSError:
        lines = []
    for line in lines:
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            kharab += 1
    return rows, kharab


def capture_open_funding(root=None, now=None, rates=None):
    """Har cohort scan par khuli trade funding accrual log.

    rates: scan mein pehle se aaya funding jawab {symbol: rate}
    ho to wohi reuse, extra API call kabhi nahi. Rate na mile
    to 0.01%/8h assumption estimate flag ke saath, asal dawa
    nahi. Settlement event boundary par ek dafa (dedupe),
    interim snapshot har scan slot alag — summary mein dono
    kabhi jama nahi hote siwaye settlement+aakhri interim ke.
    Fail ho to scan nahi rukta (caller best-effort)."""
    now = (now or datetime.now(PKT)).astimezone(PKT)
    base = Path(root) if root else REPO_ROOT
    _, opened = _raw_ledgers(base)
    existing, _ = _read_accrual_events(base)
    seen = {e.get("dedupe_key") for e in existing}
    slot = now.replace(minute=0 if now.minute < 30 else 30,
                       second=0, microsecond=0)
    new = []
    for t in opened:
        start = _parse_time(t.get("opened_at")
                            or t.get("opened_at_pkt"))
        notional = _num(t.get("notional"))
        if not start or not notional or start > now:
            continue
        rate = _num((rates or {}).get(t.get("symbol")))
        basis = "scan_funding_jawab" if rate is not None \
            else "0.01%/8h_assumption"
        if rate is None:
            rate = _funding_rate(t)
            basis = "record_rate" if rate is not None \
                else "0.01%/8h_assumption"
        if rate is None:
            rate = FUNDING_ESTIMATE_RATE_8H
        sign = 1.0 if t.get("direction") == "long" else -1.0
        # long positive rate par deta hai (cost +), short leta
        # hai (cost -); ulta rate par nishan ulta.
        full = sign * rate * notional
        key = _trade_key(t)
        bounds = _settlement_boundaries(start, now)
        for b in bounds:
            dk = f"settlement|{key}|{b.isoformat()}"
            if dk in seen:
                continue
            seen.add(dk)
            new.append({
                "kind": "settlement", "dedupe_key": dk,
                "trade_key": key, "symbol": t.get("symbol"),
                "source": t.get("_source"),
                "direction": t.get("direction"),
                "settlement_at_pkt": b.isoformat(),
                "captured_at_pkt": now.isoformat(),
                "funding_rate": rate, "notional": notional,
                "amount_cost": _r(full, 6),
                "estimate": basis == "0.01%/8h_assumption",
                "basis": basis, "paper_only": True})
        last_b = bounds[-1] if bounds else start
        interim_h = max(0.0, (now - last_b).total_seconds()
                        / 3600.0)
        dk = f"interim|{key}|{slot.isoformat()}"
        if dk not in seen:
            seen.add(dk)
            new.append({
                "kind": "interim_estimate", "dedupe_key": dk,
                "trade_key": key, "symbol": t.get("symbol"),
                "source": t.get("_source"),
                "direction": t.get("direction"),
                "captured_at_pkt": now.isoformat(),
                "since_pkt": last_b.isoformat(),
                "umar_ghantay_kul": _r(
                    (now - start).total_seconds() / 3600.0, 2),
                "interim_ghantay": _r(interim_h, 2),
                "funding_rate": rate, "notional": notional,
                "amount_cost": _r(full * interim_h / 8.0, 6),
                "estimate": True, "basis": basis,
                "paper_only": True})
    if new:
        path = base / "data" / FUNDING_ACCRUAL_EVENTS
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            for e in new:
                fh.write(json.dumps(e, ensure_ascii=False)
                         + "\n")
    return {"naye_event": len(new),
            "settlement": sum(e["kind"] == "settlement"
                              for e in new),
            "interim": sum(e["kind"] == "interim_estimate"
                           for e in new)}


def funding_accrual_summary(root, opened, now):
    events, kharab = _read_accrual_events(root)
    settle = [e for e in events if e.get("kind") == "settlement"]
    interim = [e for e in events
               if e.get("kind") == "interim_estimate"]
    open_keys = {_trade_key(t) for t in opened}
    aakhri = {}
    for e in interim:
        aakhri[e.get("trade_key")] = e
    khuli_rows = []
    for t in opened:
        key = _trade_key(t)
        s_sub = [e for e in settle if e.get("trade_key") == key]
        i_last = aakhri.get(key)
        s_kul = sum(_num(e.get("amount_cost")) or 0 for e in s_sub)
        i_kul = (_num(i_last.get("amount_cost")) or 0) \
            if i_last else 0.0
        khuli_rows.append({
            "symbol": t.get("symbol"), "source": t.get("_source"),
            "direction": t.get("direction"),
            "settlement_ginti": len(s_sub),
            "settlement_cost_kul": _r(s_kul, 6),
            "interim_estimate_aakhri": _r(i_kul, 6),
            "jama_shuda_cost": _r(s_kul + i_kul, 6),
            "funding_rate": (i_last or {}).get("funding_rate"),
            "basis": (i_last or {}).get("basis"),
            "estimate": True})
    return {
        "settlement_event": len(settle),
        "settlement_cost_kul": _r(sum(
            _num(e.get("amount_cost")) or 0 for e in settle), 6),
        "interim_snapshot": len(interim),
        "khuli_jama_shuda_cost": _r(sum(
            r["jama_shuda_cost"] for r in khuli_rows), 6),
        "khuli_tafseel": khuli_rows,
        "band_trade_settlement_event": len(
            [e for e in settle
             if e.get("trade_key") not in open_keys]),
        "kharab_satar": kharab,
        "double_count_hifazat": (
            "Settlement aur interim alag ginti; jama sirf "
            "settlement kul + har khuli trade ka aakhri interim, "
            "purane interim snapshot kabhi jama nahi."),
        "note": ("Rate scan/record se na mile to 0.01%/8h "
                 "assumption estimate flag ke saath; asal "
                 "exchange funding dawa nahi, qaida nahi badalta."),
    }


def _cost_split(t):
    notional = _num(t.get("notional")) or 500.0
    costs = _num(t.get("costs"))
    fee = notional * 0.001
    slip = notional * 0.0004
    return {"fee": _r(fee, 6), "slippage": _r(slip, 6),
            "funding": _r(costs - fee - slip, 6)
            if costs is not None else None,
            "kul_costs": costs,
            "basis": "fee 0.05%x2 + slippage 0.02%x2 + "
                     "funding baqi (reset._costs formula)"}


def audit_alert(root):
    """21:01 audit: XRP exit + BTC entry exact record jaanch."""
    base = Path(root) if root else REPO_ROOT
    danger = _read_json(base / "data" / "danger_skills.json")
    closed = danger.get("closed_trades") or []
    xrp = next((t for t in reversed(closed)
                if t.get("symbol") == "XRPUSDT"), None)
    btc = danger.get("open_trade")
    if not (isinstance(btc, dict)
            and btc.get("symbol") == "BTCUSDT"):
        btc = None
    return {
        "xrp_exit": None if not xrp else {
            "symbol": "XRPUSDT", "direction": xrp.get("direction"),
            "entry": xrp.get("entry"), "exit": xrp.get("exit"),
            "exit_reason": xrp.get("exit_reason"),
            "exit_at_pkt": xrp.get("exit_at"),
            "exit_bar": [xrp.get("exit_bar_open_at"),
                         xrp.get("exit_bar_close_at")],
            "exit_detected_at_pkt": xrp.get("exit_detected_at"),
            "gross_pnl": xrp.get("gross_pnl"),
            "net_pnl": xrp.get("pnl"),
            "cost_split": _cost_split(xrp),
            "wazahat": ("Exit lamha candle ke andar maloom "
                        "nahi; exit_at bar close boundary hai, "
                        "detected scan waqt alag darj hai.")},
        "btc_entry": None if not btc else {
            "symbol": "BTCUSDT", "direction": btc.get("direction"),
            "entry": btc.get("entry"), "stop": btc.get("stop"),
            "target": btc.get("target"),
            "entry_ts_pkt": btc.get("opened_at_pkt"),
            "entry_price_at_pkt": btc.get("entry_price_at_pkt"),
            "margin": btc.get("margin"),
            "notional": btc.get("notional"),
            "leverage": btc.get("leverage")},
    }

def funding_report(closed, opened, now, root=None):
    rates = [_funding_rate(t) for t in closed + opened]
    known = [r for r in rates if r is not None]
    buckets_def = (("manfi", "Funding <0"), ("sifar_qareeb", "0-0.01%"),
                   ("darmiyan", "0.01-0.05%"), ("zyada", ">=0.05%"),
                   ("maloom_nahi", "Funding maloom nahi"))

    def bucket(rate):
        if rate is None:
            return "maloom_nahi"
        if rate < 0:
            return "manfi"
        if rate < 0.0001:
            return "sifar_qareeb"
        if rate < 0.0005:
            return "darmiyan"
        return "zyada"

    grouped = defaultdict(list)
    for t in closed:
        grouped[bucket(_funding_rate(t))].append(t)
    buckets = {}
    for key, label in buckets_def:
        sub = grouped.get(key, [])
        pnl = [_num(t.get("pnl")) or 0.0 for t in sub]
        win = sum(p > 0 for p in pnl)
        buckets[key] = {
            "label": label, "band_trade": len(sub), "win": win,
            "lose": len(sub) - win,
            "win_pct": _r(100.0 * win / len(sub), 2) if sub else None,
            "net_pnl": _r(sum(pnl)),
            "expectancy": _r(sum(pnl) / len(sub)) if sub else None,
            "nishan": confidence_label(len(sub)),
            "warning": WARNING if len(sub) < 30 else None}
    khuli = []
    for t in opened:
        start = _parse_time(t.get("opened_at")
                            or t.get("opened_at_pkt"))
        umar_h = (now - start).total_seconds() / 3600.0 \
            if start else None
        notional = _num(t.get("notional"))
        rate = _funding_rate(t)
        est = None
        if umar_h is not None and notional:
            est = notional * (rate if rate is not None
                              else FUNDING_ESTIMATE_RATE_8H) \
                * (umar_h / 8.0)
        khuli.append({
            "symbol": t.get("symbol"), "source": t.get("_source"),
            "direction": t.get("direction"),
            "entry_funding_rate": rate,
            "umar_ghantay": _r(umar_h, 2),
            "notional": notional,
            "running_cost_andaza": _r(est),
            "estimate": True,
            "basis": "record_rate" if rate is not None
            else "0.01%/8h_assumption"})
    return {
        "band_trade": len(closed), "khuli_trade": len(opened),
        "funding_record_wali": len(known),
        "entry_funding_rate": _agg(known),
        "buckets": buckets, "khuli_running_cost": khuli,
        "accrual": funding_accrual_summary(root, opened, now),
        "audit_alert": audit_alert(root),
        "halat": ("sample_chhota_saboot_nahi"
                  if len(known) < 30 else "parkha_ja_sakta"),
        "note": ("Entry funding rate record se hi; na ho to "
                 "maloom_nahi. Khuli trade running cost sirf "
                 "estimate flag ke saath andaza hai, asal fee "
                 "dawa nahi. Bucket natija baray sample baad."),
    }


# ------------------------------------------------------ 19 exposure
def _daily_open_trades(root):
    """Daily 10->100 khuli trade: cohort signal ka mirror hai,
    per-ledger mein alag, cross-ledger unique mein dobara nahi."""
    base = Path(root) if root else REPO_ROOT
    daily = _read_json(base / "data" / "daily_target.json")
    out = []
    for day, ledger in sorted((daily.get("days") or {}).items()):
        if not isinstance(ledger, dict):
            continue
        t = ledger.get("open_trade")
        if isinstance(t, dict):
            tf = t.get("timeframe_minutes")
            out.append({**t, "_source": "daily_10_to_100",
                        "_tf": tf, "_mirror": True,
                        "_mirror_of": f"cohort_{tf}m" if tf else None,
                        "_daily_day": day})
    return out


def _exposure_summary(rows):
    margin = sum(r["margin"] or 0 for r in rows)
    notional = sum(r["notional"] or 0 for r in rows)
    sides = {}
    for side in ("long", "short", "maloom_nahi"):
        sub = [r for r in rows if r["direction"] == side]
        sm = sum(r["margin"] or 0 for r in sub)
        sn = sum(r["notional"] or 0 for r in sub)
        sides[side] = {
            "khuli": len(sub), "margin_kul": _r(sm),
            "notional_kul": _r(sn),
            "margin_hissa_pct": _r(100.0 * sm / margin, 2)
            if margin else None,
            "notional_hissa_pct": _r(100.0 * sn / notional, 2)
            if notional else None,
            "sab_stop_net_nuqsan_andaza": _r(sum(
                r["sab_stop_net_nuqsan_andaza"] or 0 for r in sub))
            if sub and all(
                r["sab_stop_net_nuqsan_andaza"] is not None
                for r in sub) else None}
    known = [r for r in rows
             if r["direction"] in ("long", "short")]
    dominant = max(("long", "short"),
                   key=lambda x: sides[x]["margin_kul"] or 0) \
        if known else None
    return {
        "khuli": len(rows), "margin_kul": _r(margin),
        "notional_kul": _r(notional), "side_wise": sides,
        "ghalib_simt": dominant,
        "ghalib_margin_hissa_pct":
            sides[dominant]["margin_hissa_pct"]
            if dominant else None,
        "ek_simt": bool(len(known) >= 2 and len(
            {r["direction"] for r in known}) == 1),
        "sab_stop_gross_nuqsan_andaza": _r(sum(
            r["stop_gross_nuqsan_andaza"] or 0 for r in rows))
        if rows and all(r["stop_gross_nuqsan_andaza"] is not None
                        for r in rows) else None,
        "sab_stop_kharch_andaza": _r(sum(
            r["kharch_andaza"] or 0 for r in rows))
        if rows and all(r["kharch_andaza"] is not None
                        for r in rows) else None,
        "sab_stop_net_nuqsan_andaza": _r(sum(
            r["sab_stop_net_nuqsan_andaza"] or 0 for r in rows))
        if rows and all(
            r["sab_stop_net_nuqsan_andaza"] is not None
            for r in rows) else None,
        "stop_data_maloom_nahi": sum(
            r["sab_stop_net_nuqsan_andaza"] is None for r in rows),
    }


def exposure_report(opened, now, root=None):
    # Daily mirror per-ledger ke liye jodo; caller ne pehle se
    # diya ho to dobara nahi. Extra API call bilkul nahi:
    # mark/unrealized mojooda open-trade-board snapshot se,
    # funding mojooda accrual summary se reuse hota hai.
    trades = list(opened or [])
    if root is not None and not any(
            t.get("_source") == "daily_10_to_100" for t in trades):
        trades += _daily_open_trades(root)
    base = Path(root) if root else REPO_ROOT
    board = _read_json(base / "docs" / "library"
                       / "open-trade-board.json") if root else {}
    marks = {}
    for r in board.get("khuli_trades") or []:
        if isinstance(r, dict):
            marks[(r.get("source"), r.get("symbol"),
                   r.get("direction"))] = r
    accrual = {}
    if root is not None:
        try:
            summary = funding_accrual_summary(
                root, [t for t in trades if not t.get("_mirror")],
                now)
            for r in summary.get("khuli_tafseel") or []:
                accrual[(r.get("source"), r.get("symbol"),
                         r.get("direction"))] = r
        except Exception:
            accrual = {}
    rows = []
    for t in trades:
        entry, stop = _num(t.get("entry")), _num(t.get("stop"))
        notional = _num(t.get("notional"))
        direction = str(t.get("direction") or "maloom_nahi").lower()
        if direction not in ("long", "short"):
            direction = "maloom_nahi"
        stop_pct = (100.0 * abs(entry - stop) / entry
                    if entry and stop else None)
        stop_gross = (notional * stop_pct / 100.0
                      if notional is not None
                      and stop_pct is not None else None)
        opened_at = t.get("opened_at") or t.get("opened_at_pkt")
        start = _parse_time(opened_at)
        acc = accrual.get((t.get("_source"), t.get("symbol"),
                           direction)) or {}
        funding = _num(acc.get("jama_shuda_cost"))
        if funding is None and notional is not None and start:
            # Accrual record na ho to wohi 0.01%/8h assumption,
            # estimate label ke saath; asal dawa nahi.
            hours = max(0.0, (now - start).total_seconds() / 3600.0)
            rate = _funding_rate(t)
            if rate is None:
                rate = FUNDING_ESTIMATE_RATE_8H
            sign = 1.0 if direction == "long" else -1.0
            funding = sign * rate * notional * hours / 8.0
        fee = notional * 0.001 if notional is not None else None
        slippage = (notional * 0.0004
                    if notional is not None else None)
        kharch = (fee + slippage + (funding or 0)
                  if fee is not None else None)
        mark = marks.get((t.get("_source"), t.get("symbol"),
                          direction)) or {}
        rows.append({
            "symbol": t.get("symbol"), "source": t.get("_source"),
            "ledger": t.get("_source"), "direction": direction,
            "timeframe_minutes": t.get("_tf"),
            "entry": entry, "stop": stop,
            "target": _num(t.get("target")),
            "margin": _num(t.get("margin")),
            "leverage": _num(t.get("leverage")),
            "notional": notional, "opened_at": opened_at,
            "mirror": bool(t.get("_mirror")),
            "mirror_of": t.get("_mirror_of"),
            "daily_day": t.get("_daily_day"),
            "stop_faasla_pct": _r(stop_pct, 4),
            "stop_gross_nuqsan_andaza": _r(stop_gross),
            "fee_andaza": _r(fee), "slippage_andaza": _r(slippage),
            "funding_accrual_andaza": _r(funding, 6),
            "funding_basis": acc.get("basis")
            or "0.01%/8h_assumption",
            "kharch_andaza": _r(kharch),
            "sab_stop_net_nuqsan_andaza":
                _r(-(stop_gross + kharch))
                if stop_gross is not None and kharch is not None
                else None,
            "mark_price_snapshot": mark.get("live_price"),
            "mark_at_pkt": mark.get("live_at_pkt"),
            "unrealized_gross_snapshot":
                mark.get("unrealized_gross_pnl_farzi"),
            "unrealized_r_snapshot": mark.get("unrealized_r"),
            "estimate": True})
    unique = [r for r in rows if not r["mirror"]]
    per_ledger = {}
    for ledger in sorted({str(r["ledger"]) for r in rows}):
        per_ledger[ledger] = _exposure_summary(
            [r for r in rows if str(r["ledger"]) == ledger])
    cross = _exposure_summary(unique)
    symbols = defaultdict(int)
    for r in unique:
        symbols[str(r["symbol"])] += 1
    events, kharab = _read_exposure_events(root) \
        if root is not None else ([], 0)
    return {
        "khuli_trade": len(unique),
        "khuli_per_ledger_kul": len(rows),
        "side_wise": cross["side_wise"],
        "margin_exposure_kul": cross["margin_kul"],
        "notional_exposure_kul": cross["notional_kul"],
        "ek_simt": cross["ek_simt"],
        "ghalib_simt": cross["ghalib_simt"],
        "ghalib_margin_hissa_pct":
            cross["ghalib_margin_hissa_pct"],
        "sab_stop_net_nuqsan_andaza":
            cross["sab_stop_net_nuqsan_andaza"],
        "cross_ledger_unique": cross,
        "per_ledger": per_ledger,
        "daily_mirror": [r for r in rows if r["mirror"]],
        "ek_coin_dohrana": {k: v for k, v in symbols.items()
                            if v > 1},
        "khuli_tafseel": rows,
        "capture_event_kul": len(events),
        "capture_kharab_satar": kharab,
        "aakhri_capture": events[-1] if events else None,
        "mark_snapshot_at_pkt": board.get("updated_at_pkt"),
        "note": ("Ek-simt exposure risk: per-ledger aur "
                 "cross-ledger unique alag; Daily mirror cross "
                 "mein dobara nahi gina. Sab stop ek saath hit "
                 "hon to net nuqsan fee+slippage+funding "
                 "accrual estimate samet hai, asal fill dawa "
                 "nahi. Extra API call zero; sirf log, size/"
                 "risk/gate qaida nahi badalta."),
    }


def _read_exposure_events(root):
    base = Path(root) if root else REPO_ROOT
    rows, kharab = [], 0
    try:
        lines = (base / "data" / EXPOSURE_RISK_EVENTS) \
            .read_text(encoding="utf-8").splitlines()
    except OSError:
        lines = []
    for line in lines:
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            kharab += 1
    return rows, kharab


def capture_exposure_risk(root=None, now=None):
    """Nayi entry/open-set par exposure snapshot event log.

    Open set signature badlay tabhi naya event; wohi scan
    dobara chale to dedupe. Extra API call zero, fail ho to
    caller scan nahi rokta. Sirf report, qaida nahi."""
    now = (now or datetime.now(PKT)).astimezone(PKT)
    base = Path(root) if root else REPO_ROOT
    _, opened = _raw_ledgers(base)
    rep = exposure_report(opened, now, root=base)
    signature = "|".join(sorted(
        f"{r['ledger']}:{r['symbol']}:{r['direction']}:"
        f"{r['opened_at']}:{r['margin']}:{r['notional']}"
        for r in rep["khuli_tafseel"]))
    events, _ = _read_exposure_events(base)
    if events and events[-1].get("signature") == signature:
        return {"naya_event": 0, "signature": signature,
                "report": rep}
    event = {
        "kind": "exposure_risk_snapshot",
        "captured_at_pkt": now.isoformat(),
        "signature": signature,
        "khuli_trade": rep["khuli_trade"],
        "margin_exposure_kul": rep["margin_exposure_kul"],
        "notional_exposure_kul": rep["notional_exposure_kul"],
        "ek_simt": rep["ek_simt"],
        "ghalib_simt": rep["ghalib_simt"],
        "ghalib_margin_hissa_pct":
            rep["ghalib_margin_hissa_pct"],
        "sab_stop_net_nuqsan_andaza":
            rep["sab_stop_net_nuqsan_andaza"],
        "cross_ledger_unique": rep["cross_ledger_unique"],
        "per_ledger": rep["per_ledger"],
        "khuli_tafseel": rep["khuli_tafseel"],
        "paper_only": True, "rule_change": "NONE"}
    path = base / "data" / EXPOSURE_RISK_EVENTS
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(event, ensure_ascii=False) + "\n")
    return {"naya_event": 1, "signature": signature,
            "report": rep}


# ------------------------------------------------- 12 signal spread
def signal_spread_report(root, now):
    base = Path(root) if root else REPO_ROOT
    path = base / "data" / "cross_exchange_diary_events.jsonl"
    rows, kharab, seen = [], 0, set()
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        lines = []
    for line in lines:
        if not line.strip():
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            kharab += 1
            continue
        key = ev.get("dedupe_key") or json.dumps(ev, sort_keys=True)
        if key in seen:
            continue
        seen.add(key)
        rows.append(ev)
    spreads = [_num(r.get("spread_pct")) for r in rows]
    buckets_def = (("tang", "Spread <0.05%"), ("darmiyan", "0.05-0.2%"),
                   ("chaura", "0.2-0.5%"), ("hadd_se_zyada", ">=0.5%"),
                   ("maloom_nahi", "Spread maloom nahi"))

    def bucket(v):
        if v is None:
            return "maloom_nahi"
        if v < 0.05:
            return "tang"
        if v < 0.2:
            return "darmiyan"
        if v < 0.5:
            return "chaura"
        return "hadd_se_zyada"

    buckets = {}
    for key, label in buckets_def:
        sub = [r for r in rows
               if bucket(_num(r.get("spread_pct"))) == key]
        buckets[key] = {
            "label": label, "signal": len(sub),
            "pass": sum(bool(r.get("passed")) for r in sub),
            "fail": sum(not r.get("passed") for r in sub)}
    return {
        "kul_signal": len(rows),
        "pass": sum(bool(r.get("passed")) for r in rows),
        "fail": sum(not r.get("passed") for r in rows),
        "spread_pct": _agg(spreads), "buckets": buckets,
        "kharab_satar": kharab,
        "aakhri_signal": [
            {k: r.get(k) for k in
             ("at_pkt", "symbol", "direction", "spread_pct",
              "max_spread_pct", "passed", "reason_code")}
            for r in rows[-10:]],
        "note": ("Ek hi spread log: har signal cross-exchange "
                 "spread aur gate natija (No.22 spread bucket "
                 "is mein jama). Bid/ask record nahi, andaza "
                 "nahi. 0.5% hadd nahi badli."),
    }


# ---------------------------------------------------- 13 duration/net
def duration_net_report(closed, now):
    rows = []
    for t in closed:
        pnl = _num(t.get("pnl"))
        if pnl is None:
            continue
        rows.append({"symbol": t.get("symbol"),
                     "source": t.get("_source"),
                     "direction": t.get("direction")
                     or "maloom_nahi",
                     "duration_minutes": _r(_duration_minutes(t), 2),
                     "pnl": pnl,
                     "outcome": "win" if pnl > 0 else "lose"
                     if pnl < 0 else "breakeven"})
    buckets_def = (("15m_se_kam", "Muddat <15m"),
                   ("15_60m", "Muddat 15-60m"),
                   ("1_4h", "Muddat 1-4h"), ("4h_plus", "Muddat >=4h"),
                   ("maloom_nahi", "Muddat maloom nahi"))

    def bucket(v):
        if v is None:
            return "maloom_nahi"
        if v < 15:
            return "15m_se_kam"
        if v < 60:
            return "15_60m"
        if v < 240:
            return "1_4h"
        return "4h_plus"

    buckets = {}
    for key, label in buckets_def:
        sub = [r for r in rows
               if bucket(r["duration_minutes"]) == key]
        win = sum(r["outcome"] == "win" for r in sub)
        net = sum(r["pnl"] for r in sub)
        buckets[key] = {
            "label": label, "band_trade": len(sub), "win": win,
            "lose": len(sub) - win,
            "win_pct": _r(100.0 * win / len(sub), 2) if sub else None,
            "net_pnl": _r(net),
            "expectancy": _r(net / len(sub)) if sub else None,
            "duration_minutes": _agg(
                [r["duration_minutes"] for r in sub]),
            "nishan": confidence_label(len(sub)),
            "warning": WARNING if len(sub) < 30 else None}
    win_d = [r["duration_minutes"] for r in rows
             if r["outcome"] == "win"]
    lose_d = [r["duration_minutes"] for r in rows
              if r["outcome"] == "lose"]
    return {
        "kul_band": len(rows), "buckets": buckets,
        "win_duration_minutes": _agg(win_d),
        "lose_duration_minutes": _agg(lose_d),
        "raw_muddat_record": len([r for r in rows
                                  if r["duration_minutes"]
                                  is not None]),
        "note": ("Raw muddat record se lazmi; bucket natija "
                 "baray sample (band 30+) ke baad hi pakka. "
                 "No.23 holding-duration is mein jama, alag nahi."),
    }


# ---------------------------------------------------------------- pack
def build_pack(root=None, now=None) -> dict:
    now = (now or datetime.now(PKT)).astimezone(PKT)
    rows, quality = collect_trades(root)
    closed, opened = _raw_ledgers(root)
    pack = {
        "paper_only": True,
        "warning": ("Sirf farzi paisa, asal paisa/login/order "
                    "kabhi nahi. Munafa zamanat nahi."),
        "chief_faisla": ("2027-01-02 Gemini HAAN 10 Bot ideas "
                         "implement, NA 9 skip, repeat nahi."),
        "updated_at_pkt": now.isoformat(),
        "expectancy_costs": expectancy_costs_report(rows, now),
        "cost_share": cost_share_report(rows, now),
        "missed_slot": missed_slot_report(root, now),
        "entry_slippage": entry_slippage_report(root, now),
        "funding": funding_report(closed, opened, now, root),
        "exposure": exposure_report(opened, now, root=root),
        "signal_spread": signal_spread_report(root, now),
        "duration_net": duration_net_report(closed, now),
        # 18: 6-pack No.3 mein jama — raw stop% ke saath dobara
        # hisaab yahan sirf hawala, dohra diary nahi.
        "stop_distance_jama": {
            "jama_hai": "six_diary_pack.stop_faasa (No.3)",
            "raw_stop_pct_record": len(
                [r for r in rows
                 if r["stop_distance_pct"] is not None]),
            "kul": stop_faasa_report(rows, quality, now)["kul"]},
        "data_quality": quality,
    }
    pack["dashboard_lines"] = report_lines(pack)
    return pack


def write_snapshot(now=None, root=None) -> dict:
    base = Path(root) if root else REPO_ROOT
    pack = build_pack(base, now=now)
    dest_dir = base / "docs" / "library"
    dest_dir.mkdir(parents=True, exist_ok=True)
    targets = {"ten-diary-pack.json": pack}
    for key, filename in SNAPSHOTS.items():
        targets[filename] = {
            "paper_only": True,
            "updated_at_pkt": pack["updated_at_pkt"],
            key: pack[key], "data_quality": pack["data_quality"]}
    for filename, payload in targets.items():
        dest = dest_dir / filename
        tmp = dest.with_name(f".{dest.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False,
                                  indent=1) + "\n",
                       encoding="utf-8")
        os.replace(tmp, dest)
    return pack


def _fmt(v, d=4, sign=False):
    if v is None:
        return "—"
    return f"{v:+.{d}f}" if sign else f"{v:.{d}f}"


def report_lines(pack, only=None) -> list[str]:
    lines = []
    if only in (None, "expectancy_costs"):
        e = pack["expectancy_costs"]
        k = e["kul"]
        lines.append(
            f"Expectancy-after-costs: band {k['band_trade']} · win "
            f"{k['win']} ({_fmt(k['win_pct'], 2)}%) · lose "
            f"{k['lose']} ({_fmt(k['lose_pct'], 2)}%) · net "
            f"{_fmt(k['net_pnl'], sign=True)} · expectancy "
            f"{_fmt(k['expectancy'], sign=True)} ({k['nishan']})")
        for src, s in e["source_wise"].items():
            lines.append(
                f"  {src}: band {s['band_trade']} · net "
                f"{_fmt(s['net_pnl'], sign=True)} · expectancy "
                f"{_fmt(s['expectancy'], sign=True)}")
        if e["aakhri_din"]:
            d = e["aakhri_din"]
            lines.append(
                f"  aakhri din {d['din']}: band {d['band_trade']} "
                f"· net {_fmt(d['net_pnl'], sign=True)} · "
                f"expectancy {_fmt(d['expectancy'], sign=True)}")
    if only in (None, "cost_share"):
        c = pack["cost_share"]["kul"]
        h = c["hissay"]
        lines.append(
            f"Cost-share: kharch {_fmt(c['costs'])} gross ka "
            f"{_fmt(c['kul_kharch_gross_hissa_pct'], 2)}% · fee "
            f"{_fmt(h['fee']['kul'])} "
            f"({_fmt(h['fee']['gross_hissa_pct'], 2)}%) · slippage "
            f"{_fmt(h['slippage']['kul'])} "
            f"({_fmt(h['slippage']['gross_hissa_pct'], 2)}%) · "
            f"funding {_fmt(h['funding']['kul'])} "
            f"({_fmt(h['funding']['gross_hissa_pct'], 2)}%)")
    if only in (None, "missed_slot"):
        m = pack["missed_slot"]
        lines.append(
            f"Missed-slot: kul slot {m['kul_slot']} · 120s breach "
            f"{m['breach_120s_kul']} · cohort gap {m['cohort_gap_kul']}")
        for cmd, s in m["command_wise"].items():
            lines.append(
                f"  {cmd}: slot {s['slot']} · completed "
                f"{s['completed']} · failed {s['failed']} · "
                f"adhoora {s['claimed_adhoora']} · breach "
                f"{s['breach_120s']} · lag ausat "
                f"{_fmt(s['lag_seconds']['ausat'], 1)}s p95 "
                f"{_fmt(s['lag_seconds']['p95'], 1)}s")
    if only in (None, "entry_slippage"):
        s = pack["entry_slippage"]
        lines.append(
            f"Entry slippage: signal {s['kul_signal']} · adverse "
            f"{s['adverse']} · favourable {s['favourable']} · "
            f"adverse ausat {_fmt(s['adverse_bps']['ausat'], 2)}bps"
            f" median {_fmt(s['adverse_bps']['median'], 2)}bps · "
            f"edge khaya ausat {_fmt(s['edge_khaya_r']['ausat'])}R")
    if only in (None, "funding"):
        f = pack["funding"]
        lines.append(
            f"Funding log: band {f['band_trade']} · khuli "
            f"{f['khuli_trade']} · funding record wali "
            f"{f['funding_record_wali']} · {f['halat']}")
        a = f.get("accrual") or {}
        lines.append(
            f"  Funding accrual: settlement event "
            f"{a.get('settlement_event')} cost kul "
            f"{_fmt(a.get('settlement_cost_kul'), 6)} · interim "
            f"snapshot {a.get('interim_snapshot')} · khuli jama "
            f"shuda cost {_fmt(a.get('khuli_jama_shuda_cost'), 6)}"
            f" (settlement+aakhri interim, double-count nahi)")
        for r in a.get("khuli_tafseel") or []:
            lines.append(
                f"  accrual {r['symbol']} {r['direction']} "
                f"({r['source']}): settlement "
                f"{r['settlement_ginti']} cost "
                f"{_fmt(r['settlement_cost_kul'], 6)} · interim "
                f"{_fmt(r['interim_estimate_aakhri'], 6)} · jama "
                f"{_fmt(r['jama_shuda_cost'], 6)} · rate "
                f"{r['funding_rate']} ({r['basis']}, estimate)")
        au = f.get("audit_alert") or {}
        if au.get("xrp_exit"):
            x = au["xrp_exit"]; cs = x["cost_split"]
            lines.append(
                f"  Audit XRP exit: {x['exit_reason']} exit "
                f"{x['exit']} bar-close {x['exit_at_pkt']} "
                f"detected {x['exit_detected_at_pkt']} · gross "
                f"{_fmt(x['gross_pnl'], sign=True)} fee "
                f"{_fmt(cs['fee'], 6)} slippage "
                f"{_fmt(cs['slippage'], 6)} funding "
                f"{_fmt(cs['funding'], 6)} net "
                f"{_fmt(x['net_pnl'], sign=True)}")
        if au.get("btc_entry"):
            b = au["btc_entry"]
            lines.append(
                f"  Audit BTC entry: {b['direction']} entry "
                f"{b['entry']} stop {b['stop']} target "
                f"{b['target']} entry_ts {b['entry_ts_pkt']}")
        for b in f["buckets"].values():
            lines.append(
                f"  {b['label']}: band {b['band_trade']} · win "
                f"{_fmt(b['win_pct'], 2)}% · net "
                f"{_fmt(b['net_pnl'], sign=True)} · expectancy "
                f"{_fmt(b['expectancy'], sign=True)}")
    if only in (None, "exposure"):
        x = pack["exposure"]
        lines.append(
            f"Ek-waqt exposure: khuli {x['khuli_trade']} · long "
            f"{x['side_wise']['long']['khuli']} · short "
            f"{x['side_wise']['short']['khuli']} · margin kul "
            f"{_fmt(x['margin_exposure_kul'], 2)} · notional kul "
            f"{_fmt(x['notional_exposure_kul'], 2)} · ek-simt "
            f"{x.get('ek_simt')} ghalib {x.get('ghalib_simt')} "
            f"{_fmt(x.get('ghalib_margin_hissa_pct'), 2)}% · sab "
            f"stop net nuqsan andaza "
            f"{_fmt(x.get('sab_stop_net_nuqsan_andaza'), 4, sign=True)}"
            f" kharch samet")
        for ledger, led in (x.get("per_ledger") or {}).items():
            lines.append(
                f"  exposure {ledger}: khuli {led['khuli']} · "
                f"margin {_fmt(led['margin_kul'], 2)} · notional "
                f"{_fmt(led['notional_kul'], 2)} · ghalib "
                f"{led['ghalib_simt']} "
                f"{_fmt(led['ghalib_margin_hissa_pct'], 2)}% · sab "
                f"stop net "
                f"{_fmt(led['sab_stop_net_nuqsan_andaza'], 4, sign=True)}")
        for r in x.get("khuli_tafseel") or []:
            lines.append(
                f"  exposure {r['symbol']} {r['direction']} "
                f"({r['ledger']}{' mirror' if r['mirror'] else ''}): "
                f"margin {_fmt(r['margin'], 2)} notional "
                f"{_fmt(r['notional'], 2)} stop "
                f"{_fmt(r['stop_faasla_pct'], 4)}% sab-stop net "
                f"{_fmt(r['sab_stop_net_nuqsan_andaza'], 4, sign=True)}"
                f" · mark snapshot {r['mark_price_snapshot']} "
                f"unrealized gross "
                f"{_fmt(r['unrealized_gross_snapshot'], 4, sign=True)}"
                f" funding accrual "
                f"{_fmt(r['funding_accrual_andaza'], 6)}")
    if only in (None, "signal_spread"):
        s = pack["signal_spread"]
        lines.append(
            f"Signal spread: signal {s['kul_signal']} · pass "
            f"{s['pass']} · fail {s['fail']} · spread ausat "
            f"{_fmt(s['spread_pct']['ausat'])}% median "
            f"{_fmt(s['spread_pct']['median'])}% p95 "
            f"{_fmt(s['spread_pct']['p95'])}%")
    if only in (None, "duration_net"):
        d = pack["duration_net"]
        lines.append(
            f"Duration vs net: kul band {d['kul_band']} · raw "
            f"muddat record {d['raw_muddat_record']} · win muddat "
            f"ausat {_fmt(d['win_duration_minutes']['ausat'], 1)}m"
            f" · lose ausat "
            f"{_fmt(d['lose_duration_minutes']['ausat'], 1)}m")
        for b in d["buckets"].values():
            lines.append(
                f"  {b['label']}: band {b['band_trade']} · win "
                f"{_fmt(b['win_pct'], 2)}% · net "
                f"{_fmt(b['net_pnl'], sign=True)} · expectancy "
                f"{_fmt(b['expectancy'], sign=True)} ({b['nishan']})")
    return lines
