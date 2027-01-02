"""6 Bot diary pack — sirf report, qaida kabhi nahi badalta.

Chief faisla 2027-01-02 10:02 PKT: Gemini HAAN walay 6 Paper
Bot ideas implement, baqi skip. Sab sirf report/diary, paper/
farzi hi, asal paisa/login/order kabhi nahi:

1. Near-miss diary — jo candidate sirf ek gate se rukay us ka
   shadow natija (baad walay scan ki live qeematon se, sparse
   label ke saath) gate-wise log.
2. Cost-killer report — har band trade fee/slippage/funding
   hissa alag; munafa asal edge se hai ya cost kha rahi hai.
3. Stop-faasa bucket report — band trade stop faaslay bucket
   win/lose/net/expectancy.
4. Volume-ratio histogram — har cohort check volume ratio
   bucket (<1, 1-2, 2-3, 3+). Volume>=3 gate nahi badalta.
5. Data freshness diary — candle umar aur live ticker waqt
   farq har cohort scan par.
6. Zero-entry streak + nearest candidate board — lagatar
   kitne ghantay entry nahi, sab se qareeb candidate kis gate
   se kitna door, ek satar.

Har diary core + 5 enhancements (docstring/report mein ginay).
Scan event log data/six_diary_events.jsonl mein cohort scan se
record hota hai (dedupe slot+symbol+timeframe par); band-trade
diaries asal ledgers se hain, mirror portfolio/daily dobara
nahi ginay. Jo record mein nahi woh maloom_nahi, andaza nahi.
Diary fail ho to scan kabhi nahi rukta (record best-effort).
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
SNAPSHOTS = {
    "near_miss": "near-miss-diary.json",
    "cost_killer": "cost-killer-report.json",
    "stop_faasa": "stop-faasa-bucket.json",
    "volume_histogram": "volume-histogram.json",
    "data_freshness": "data-freshness-diary.json",
    "zero_entry": "zero-entry-board.json",
}
# Near-miss shadow farzi size: maujooda cohort size (margin 100,
# 5x, notional 500) aur round-trip cost assumption 0.14% notional.
SHADOW_NOTIONAL = 500.0
SHADOW_COST_PCT = 0.14


def _num(v):
    try:
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return None


def _r(v, d=6):
    return None if v is None else round(v, d)


def _read_json(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _parse_time(text):
    if not text:
        return None
    try:
        dt = datetime.fromisoformat(str(text))
    except ValueError:
        return None
    return dt.replace(tzinfo=PKT) if dt.tzinfo is None \
        else dt.astimezone(PKT)


# ---------------------------------------------------------------- events
def events_path(root=None) -> Path:
    override = os.environ.get("PAPER_SIX_DIARY_EVENTS")
    if override:
        return Path(override)
    base = Path(root) if root else REPO_ROOT
    return base / "data" / "six_diary_events.jsonl"


def _enrich_diary_event(event: dict) -> dict:
    """Claude CFO 2027-01-02 15:05: har candidate par ek diary_key
    (coin|timeframe|side|signal_bar_close_at) + failed_gate_count,
    taake tamam diaries ek hi signal ko ek hi key se ginain.
    Sirf logging hai; signal/entry qaida nahi badalta."""
    ev = dict(event)
    bar_close = ev.get("signal_bar_close_at") or ev.get("slot_pkt")
    tf = ev.get("timeframe_minutes")
    cands = []
    for cand in ev.get("candidates") or []:
        if not isinstance(cand, dict):
            cands.append(cand)
            continue
        c = dict(cand)
        gates = list(c.get("failed_gates") or [])
        c["diary_key"] = "|".join([
            str(ev.get("symbol") or "").upper(),
            f"{tf}m" if tf is not None else "",
            str(c.get("direction") or "").lower(),
            str(bar_close or "")])
        c["failed_gate_count"] = len(gates)
        c["is_near_miss"] = len(gates) == 1
        c["blocking_gate"] = gates[0] if len(gates) == 1 else None
        cands.append(c)
    if cands:
        ev["candidates"] = cands
    return ev


def _candidate_fingerprint(cand):
    return json.dumps(
        {k: v for k, v in cand.items() if k != "diary_key"},
        sort_keys=True, ensure_ascii=False, default=str)


def record_scan_event(event: dict, root=None) -> bool:
    """Best-effort append; fail ho to scan nahi rukta.

    Claude CFO 2027-01-02 17:05: write-side dedupe bhi hai —
    wohi diary_key (coin|timeframe|side|signal_bar_close_at)
    dobara aaye to dohra record nahi likha jata; values alag
    hon to chupke se phenkne ke bajaye kind=diary_conflict
    record likha jata hai. Purane records mitaye nahi jate."""
    try:
        path = events_path(root)
        path.parent.mkdir(parents=True, exist_ok=True)
        ev = _enrich_diary_event(event)
        new_keys = {c.get("diary_key"): c
                    for c in ev.get("candidates") or []
                    if isinstance(c, dict) and c.get("diary_key")}
        if new_keys and path.exists():
            existing = {}
            for line in path.read_text(
                    encoding="utf-8").splitlines():
                try:
                    old = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if not isinstance(old, dict):
                    continue
                for c in old.get("candidates") or []:
                    if isinstance(c, dict) and c.get("diary_key"):
                        existing.setdefault(c["diary_key"], c)
            dup = [k for k in new_keys if k in existing]
            if dup and len(dup) == len(new_keys):
                conflicts = [
                    k for k in dup
                    if _candidate_fingerprint(existing[k])
                    != _candidate_fingerprint(new_keys[k])]
                if conflicts:
                    with path.open("a", encoding="utf-8") as fh:
                        fh.write(json.dumps({
                            "kind": "diary_conflict",
                            "paper_only": True,
                            "at_pkt": ev.get("at_pkt"),
                            "symbol": ev.get("symbol"),
                            "timeframe_minutes":
                                ev.get("timeframe_minutes"),
                            "conflict_keys": conflicts,
                            "candidates": [new_keys[k]
                                           for k in conflicts],
                        }, ensure_ascii=False) + "\n")
                return True
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(ev, ensure_ascii=False) + "\n")
        return True
    except OSError:
        return False


def read_events(root=None):
    path = events_path(root)
    rows, kharab = [], 0
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return rows, kharab
    seen = set()
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            kharab += 1
            continue
        if not isinstance(ev, dict):
            kharab += 1
            continue
        if ev.get("kind") == "diary_conflict":
            continue
        if ev.get("kind") != "cohort_check":
            kharab += 1
            continue
        key = (ev.get("signal_bar_close_at") or ev.get("slot_pkt"),
               ev.get("symbol"), ev.get("timeframe_minutes"))
        if key in seen:  # wohi slot dobara scan = duplicate
            continue
        seen.add(key)
        rows.append(ev)
    rows.sort(key=lambda e: str(e.get("at_pkt") or ""))
    return rows, kharab


# ---------------------------------------------------------------- trades
def _cost_breakdown(trade):
    raw = trade.get("costs")
    fee = slip = funding = None
    total = None
    if isinstance(raw, dict):
        total = _num(raw.get("total_cost"))
        e, x = _num(raw.get("entry_fee")), _num(raw.get("exit_fee"))
        if e is not None or x is not None:
            fee = (e or 0.0) + (x or 0.0)
        slip = _num(raw.get("slippage_cost"))
        funding = _num(raw.get("funding_cost"))
    else:
        total = _num(raw)
    e, x = _num(trade.get("entry_fee")), _num(trade.get("exit_fee"))
    if fee is None and (e is not None or x is not None):
        fee = (e or 0.0) + (x or 0.0)
    if total is None:
        total = fee or 0.0
    return total, fee, slip, funding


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
    total, fee, slip, funding = _cost_breakdown(trade)
    gross = _num(trade.get("gross_pnl"))
    if gross is None:
        gross = pnl + total
    entry, stop = _num(trade.get("entry")), _num(trade.get("stop"))
    stop_pct = _num(trade.get("stop_distance_pct"))
    if stop_pct is None and entry and stop is not None:
        stop_pct = abs(entry - stop) / entry * 100.0
    return {
        "source": source, "symbol": str(trade.get("symbol")
                                         or "maloom_nahi"),
        "direction": str(trade.get("direction") or "maloom_nahi"),
        "timeframe_minutes": trade.get("timeframe_minutes",
                                       timeframe),
        "outcome": outcome, "pnl": round(pnl, 6),
        "gross_pnl": round(gross, 6), "costs": round(total, 6),
        "fee": _r(fee), "slippage": _r(slip),
        "funding": _r(funding),
        "margin": _num(trade.get("margin")),
        "notional": _num(trade.get("notional")),
        "stop_distance_pct": _r(stop_pct, 4),
        "opened_at": trade.get("opened_at")
        or trade.get("opened_at_pkt"),
        "paper_only": True,
    }


def collect_trades(root=None):
    base = Path(root) if root else REPO_ROOT
    data = base / "data"
    rows, quality = [], {"kharab_record": 0,
                         "mirror_duplicate_chhoray": 0,
                         "source_files": {}}
    opened = []

    def add(trades, source, timeframe=None, open_trade=None):
        accepted = 0
        for trade in trades or []:
            row = normalize_trade(trade, source, timeframe)
            if row is None:
                quality["kharab_record"] += 1
            else:
                rows.append(row)
                accepted += 1
                if row["opened_at"]:
                    opened.append(row["opened_at"])
        quality["source_files"][source] = accepted
        if isinstance(open_trade, dict):
            when = open_trade.get("opened_at") \
                or open_trade.get("opened_at_pkt")
            if when:
                opened.append(when)

    ch = _read_json(data / "challenge_10_to_100.json")
    add(ch.get("closed_trades"), "challenge_10_to_100", 60,
        ch.get("open_trade"))
    lev = _read_json(data / "leverage_experiment.json")
    for sleeve, ledger in (lev.get("sleeves") or {}).items():
        if isinstance(ledger, dict):
            add(ledger.get("closed_trades"), f"leverage_{sleeve}",
                5, ledger.get("open_trade"))
    w = _read_json(data / "wallet_20.json")
    add(w.get("closed_trades"), "wallet_20", 5, w.get("open_trade"))
    cohorts = _read_json(data / "cohorts.json")
    for label, ledger in (cohorts.get("cohorts") or {}).items():
        if isinstance(ledger, dict):
            add(ledger.get("closed_trades"), f"cohort_{label}",
                {"15m": 15, "30m": 30, "60m": 60}.get(label),
                ledger.get("open_trade"))
    dg = _read_json(data / "danger_skills.json")
    add(dg.get("closed_trades"), "danger_skills", None,
        dg.get("open_trade"))
    sy = _read_json(data / "sympathy.json")
    add(sy.get("closed_trades"), "sympathy", None,
        sy.get("open_trade"))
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
    quality["aakhri_entry_at"] = max(opened) if opened else None
    return rows, quality


def _stats(rows):
    band = len(rows)
    win = sum(r["outcome"] == "win" for r in rows)
    lose = sum(r["outcome"] in ("lose", "liquidation")
               for r in rows)
    net = sum(r["pnl"] for r in rows)
    gross = sum(r["gross_pnl"] for r in rows)
    costs = sum(r["costs"] for r in rows)
    return {
        "band_trade": band, "win": win, "lose": lose,
        "breakeven": band - win - lose,
        "win_pct": _r(100.0 * win / band, 2) if band else None,
        "lose_pct": _r(100.0 * lose / band, 2) if band else None,
        "net_pnl": _r(net), "gross_pnl": _r(gross),
        "costs": _r(costs),
        "expectancy": _r(net / band) if band else None,
        "gross_expectancy": _r(gross / band) if band else None,
        "kharch_edge_hissa_pct": _r(100.0 * costs / abs(gross), 2)
        if gross else None,
        "nishan": confidence_label(band),
        "warning": WARNING if band < 30 else None,
    }


def _bucket_stats(rows, key_fn, buckets):
    grouped = defaultdict(list)
    for row in rows:
        grouped[key_fn(row)].append(row)
    return {key: {"label": label, **_stats(grouped.get(key, []))}
            for key, label in buckets}


# ------------------------------------------------------- 2. cost-killer
def cost_killer_report(rows, quality, now):
    def part(field):
        vals = [r[field] for r in rows if r[field] is not None]
        return {"kul": _r(sum(vals)), "ginti": len(vals),
                "ausat": _r(statistics.fmean(vals)) if vals else None}
    kul = _stats(rows)
    jeet_khayi = [r for r in rows
                  if r["gross_pnl"] > 0 and r["pnl"] <= 0]
    margin_pct = [100.0 * r["costs"] / r["margin"] for r in rows
                  if r["margin"]]
    notional_pct = [100.0 * r["costs"] / r["notional"]
                    for r in rows if r["notional"]]
    source_wise = {}
    grouped = defaultdict(list)
    for r in rows:
        grouped[r["source"]].append(r)
    for name in sorted(grouped):
        source_wise[name] = _stats(grouped[name])
    return {
        "kul": kul,
        "hissay": {"fee": part("fee"), "slippage": part("slippage"),
                   "funding": part("funding"),
                   "hissa_maloom_nahi_kul": _r(sum(
                       r["costs"] for r in rows
                       if r["fee"] is None and r["slippage"] is None
                       and r["funding"] is None))},
        "cost_ne_jeet_khayi": {"band_trade": len(jeet_khayi),
                               "gross_pnl": _r(sum(
                                   r["gross_pnl"]
                                   for r in jeet_khayi)),
                               "net_pnl": _r(sum(r["pnl"]
                                                 for r in jeet_khayi))},
        "kharch_margin_pct_ausat": _r(statistics.fmean(margin_pct), 2)
        if margin_pct else None,
        "kharch_notional_pct_ausat": _r(
            statistics.fmean(notional_pct), 4)
        if notional_pct else None,
        "win": _stats([r for r in rows if r["outcome"] == "win"]),
        "lose": _stats([r for r in rows
                        if r["outcome"] in ("lose", "liquidation")]),
        "source_wise": source_wise,
        "halat": ("cost_edge_kha_rahi"
                  if kul["gross_pnl"] and kul["gross_pnl"] > 0
                  and (kul["net_pnl"] or 0) <= 0 else
                  "gross_bhi_manfi_edge_nahi"
                  if (kul["gross_pnl"] or 0) <= 0 else
                  "net_musbat_cost_baad_bhi"),
        "note": ("Fee/slippage/funding sirf record walay hissay; "
                 "scalar cost walay trade ka hissa maloom_nahi, "
                 "andaza nahi. Qaida is report se nahi badalta."),
    }


# ------------------------------------------------------- 3. stop-faasa
STOP_BUCKETS = (
    ("stop_025_se_kam", "Stop <0.25%"),
    ("stop_025_05", "Stop 0.25-0.5%"),
    ("stop_05_1", "Stop 0.5-1%"),
    ("stop_1_2", "Stop 1-2%"),
    ("stop_2_plus", "Stop >=2%"),
    ("maloom_nahi", "Stop maloom nahi"),
)


def stop_bucket(pct):
    if pct is None or pct < 0:
        return "maloom_nahi"
    if pct < 0.25:
        return "stop_025_se_kam"
    if pct < 0.5:
        return "stop_025_05"
    if pct < 1.0:
        return "stop_05_1"
    if pct < 2.0:
        return "stop_1_2"
    return "stop_2_plus"


def stop_faasa_report(rows, quality, now):
    buckets = _bucket_stats(
        rows, lambda r: stop_bucket(r["stop_distance_pct"]),
        STOP_BUCKETS)
    for key, _label in STOP_BUCKETS:
        vals = [r["stop_distance_pct"] for r in rows
                if stop_bucket(r["stop_distance_pct"]) == key
                and r["stop_distance_pct"] is not None]
        buckets[key]["stop_pct_ausat"] = _r(
            statistics.fmean(vals), 4) if vals else None
        buckets[key]["stop_pct_median"] = _r(
            statistics.median(vals), 4) if vals else None
    win = [r["stop_distance_pct"] for r in rows
           if r["outcome"] == "win"
           and r["stop_distance_pct"] is not None]
    lose = [r["stop_distance_pct"] for r in rows
            if r["outcome"] in ("lose", "liquidation")
            and r["stop_distance_pct"] is not None]
    direction_wise = {}
    for direction in ("long", "short", "maloom_nahi"):
        sub = [r for r in rows if r["direction"] == direction]
        direction_wise[direction] = _bucket_stats(
            sub, lambda r: stop_bucket(r["stop_distance_pct"]),
            STOP_BUCKETS)
    tang = buckets["stop_025_05"]
    chaura = buckets["stop_1_2"]
    return {
        "kul": _stats(rows), "buckets": buckets,
        "win_stop_pct": {"ginti": len(win), "ausat": _r(
            statistics.fmean(win), 4) if win else None},
        "lose_stop_pct": {"ginti": len(lose), "ausat": _r(
            statistics.fmean(lose), 4) if lose else None},
        "direction_wise": direction_wise,
        "tang_banam_chaura_expectancy_farq": _r(
            tang["expectancy"] - chaura["expectancy"])
        if tang["expectancy"] is not None
        and chaura["expectancy"] is not None else None,
        "halat": ("sample_chhota_saboot_nahi"
                  if tang["band_trade"] < 30
                  or chaura["band_trade"] < 30
                  else "parkha_ja_sakta"),
        "note": ("Stop faasla record stop_distance_pct ya "
                 "entry/stop se; na ho to maloom_nahi. Band 30 se "
                 "kam bucket natija pakka nahi; qaida nahi badalta."),
    }


# ------------------------------------------- 1/4/5/6 scan-event diaries
def _candidates(events):
    out = []
    for ev in events:
        for cand in ev.get("candidates") or []:
            if isinstance(cand, dict):
                out.append({**cand, "symbol": ev.get("symbol"),
                            "timeframe_minutes": ev.get(
                                "timeframe_minutes"),
                            "at_pkt": ev.get("at_pkt"),
                            "slot_pkt": ev.get("slot_pkt")})
    return out


def _shadow_outcome(cand, events, now):
    """Near-miss shadow natija baad walay scan live qeemat se.

    Sparse hai (har cohort scan par ek qeemat), is liye label
    sparse_scan_qeemat; candle high/low ka dawa nahi.
    """
    entry, stop, target = (_num(cand.get("entry")),
                           _num(cand.get("stop")),
                           _num(cand.get("target")))
    start = _parse_time(cand.get("at_pkt"))
    if not entry or stop is None or target is None or not start:
        return {"halat": "maloom_nahi"}
    sign = 1.0 if cand.get("direction") == "long" else -1.0
    deadline = start + timedelta(hours=24)
    last = None
    for ev in events:
        if ev.get("symbol") != cand.get("symbol"):
            continue
        when = _parse_time(ev.get("at_pkt"))
        price = _num(ev.get("live_price"))
        if not when or price is None or when <= start:
            continue
        if when > deadline:
            break
        last = (when, price)
        if sign * (price - stop) <= 0:
            return _shadow_result("stop", stop, entry, sign, when)
        if sign * (price - target) >= 0:
            return _shadow_result("target", target, entry, sign,
                                  when)
    if last and now >= deadline:
        return _shadow_result("time_stop", last[1], entry, sign,
                              last[0])
    return {"halat": "pending", "aakhri_qeemat": last[1] if last
            else None}


def _shadow_result(reason, exit_price, entry, sign, when):
    gross = sign * SHADOW_NOTIONAL * (exit_price / entry - 1.0)
    costs = SHADOW_NOTIONAL * SHADOW_COST_PCT / 100.0
    net = gross - costs
    return {"halat": "band", "exit_reason": reason,
            "exit": _r(exit_price, 6), "exit_at_pkt": when.isoformat(),
            "gross_pnl": _r(gross), "costs": _r(costs),
            "net_pnl": _r(net),
            "outcome": "win" if net > 0 else "lose" if net < 0
            else "breakeven", "basis": "sparse_scan_qeemat"}


def near_miss_report(events, now):
    cands = [c for c in _candidates(events)
             if len(c.get("failed_gates") or []) == 1
             and c["failed_gates"][0] != "data_not_ready"]
    rows = []
    for cand in cands:
        gate = cand["failed_gates"][0]
        rows.append({**cand, "gate": gate,
                     "shadow": _shadow_outcome(cand, events, now)})
    band = [r for r in rows if r["shadow"].get("halat") == "band"]

    def agg(sub):
        b = [r for r in sub if r["shadow"].get("halat") == "band"]
        win = sum(r["shadow"]["outcome"] == "win" for r in b)
        net = sum(r["shadow"]["net_pnl"] for r in b)
        return {"near_miss": len(sub), "band": len(b),
                "pending": len(sub) - len(b), "win": win,
                "lose": len(b) - win,
                "win_pct": _r(100.0 * win / len(b), 2) if b else None,
                "net_pnl": _r(net),
                "expectancy": _r(net / len(b)) if b else None,
                "nishan": confidence_label(len(b)),
                "warning": WARNING if len(b) < 30 else None}

    gate_wise = {}
    grouped = defaultdict(list)
    for r in rows:
        grouped[r["gate"]].append(r)
    for gate in sorted(grouped):
        gate_wise[gate] = agg(grouped[gate])
    tf_wise = {}
    grouped = defaultdict(list)
    for r in rows:
        grouped[str(r.get("timeframe_minutes"))].append(r)
    for tf in sorted(grouped):
        tf_wise[tf] = agg(grouped[tf])
    return {
        "kul": agg(rows), "gate_wise": gate_wise,
        "timeframe_wise": tf_wise,
        "aakhri_near_miss": [
            {"symbol": r["symbol"], "direction": r.get("direction"),
             "gate": r["gate"],
             "timeframe_minutes": r.get("timeframe_minutes"),
             "at_pkt": r.get("at_pkt"),
             "shadow_halat": r["shadow"].get("halat"),
             "shadow_net": r["shadow"].get("net_pnl")}
            for r in rows[-10:]],
        "note": ("Sirf ek gate se rukay candidate; shadow natija "
                 "baad walay scan ki live qeemat se hai (sparse), "
                 "candle high/low ka dawa nahi. Band 30 se kam "
                 "natija pakka nahi; qaida is diary se nahi badalta."),
    }


VOL_BUCKETS = (
    ("vol_1_se_kam", "Volume <1x"), ("vol_1_2", "Volume 1-2x"),
    ("vol_2_3", "Volume 2-3x"), ("vol_3_plus", "Volume >=3x"),
    ("maloom_nahi", "Volume maloom nahi"),
)


def volume_bucket(ratio):
    if ratio is None or ratio < 0:
        return "maloom_nahi"
    if ratio < 1:
        return "vol_1_se_kam"
    if ratio < 2:
        return "vol_1_2"
    if ratio < 3:
        return "vol_2_3"
    return "vol_3_plus"


def volume_histogram_report(events, now):
    checks = []
    for ev in events:
        ratio = _num(ev.get("volume_ratio"))
        checks.append({"symbol": ev.get("symbol"),
                       "timeframe_minutes": ev.get(
                           "timeframe_minutes"),
                       "volume_ratio": ratio,
                       "bucket": volume_bucket(ratio),
                       "at_pkt": ev.get("at_pkt")})

    def agg(sub):
        vals = [c["volume_ratio"] for c in sub
                if c["volume_ratio"] is not None]
        return {"check": len(sub),
                "hissa_pct": None,  # caller bharta hai
                "ausat": _r(statistics.fmean(vals), 3) if vals
                else None,
                "median": _r(statistics.median(vals), 3) if vals
                else None}

    kul = len(checks)
    buckets = {}
    for key, label in VOL_BUCKETS:
        sub = [c for c in checks if c["bucket"] == key]
        buckets[key] = {"label": label, **agg(sub),
                        "hissa_pct": _r(100.0 * len(sub) / kul, 2)
                        if kul else None}
    tf_wise = {}
    for tf in sorted({str(c["timeframe_minutes"]) for c in checks}):
        sub = [c for c in checks
               if str(c["timeframe_minutes"]) == tf]
        tf_wise[tf] = {key: len([c for c in sub
                                 if c["bucket"] == key])
                       for key, _ in VOL_BUCKETS}
    qareeb = sorted(
        [c for c in checks if c["volume_ratio"] is not None
         and c["volume_ratio"] < 3],
        key=lambda c: -c["volume_ratio"])[:5]
    pass_share = buckets["vol_3_plus"]["hissa_pct"]
    return {
        "kul_check": kul, "buckets": buckets,
        "timeframe_wise": tf_wise,
        "gate_pass_hissa_pct": pass_share,
        "hadd_ke_sab_qareeb": qareeb,
        "aakhri_scan_check": checks[-10:],
        "halat": ("data_abhi_jama_ho_raha" if kul < 30 else
                  "taqseem_saboot_maujood"),
        "note": ("Har cohort check ka asal volume ratio; "
                 "volume>=3 gate bilkul nahi badla, sirf taqseem "
                 "ka saboot hai."),
    }


def data_freshness_report(events, now):
    rows = []
    for ev in events:
        age = _num(ev.get("candle_age_seconds"))
        farq = _num(ev.get("live_minus_candle_close_seconds"))
        rows.append({"symbol": ev.get("symbol"),
                     "timeframe_minutes": ev.get(
                         "timeframe_minutes"),
                     "candle_age_seconds": age,
                     "live_farq_seconds": farq,
                     "live_source": ev.get("live_source"),
                     "at_pkt": ev.get("at_pkt")})

    def agg(sub, field):
        vals = [r[field] for r in sub if r[field] is not None]
        return {"ginti": len(vals),
                "ausat": _r(statistics.fmean(vals), 1) if vals
                else None,
                "median": _r(statistics.median(vals), 1) if vals
                else None,
                "p95": _r(sorted(vals)[min(len(vals) - 1,
                                           int(0.95 * len(vals)))], 1)
                if vals else None,
                "sab_zyada": _r(max(vals), 1) if vals else None}

    def bucket(age):
        if age is None:
            return "maloom_nahi"
        if age <= 120:
            return "120s_andar"
        if age <= 300:
            return "121_300s"
        return "300s_se_zyada"

    buckets = {key: len([r for r in rows
                         if bucket(r["candle_age_seconds"]) == key])
               for key in ("120s_andar", "121_300s",
                           "300s_se_zyada", "maloom_nahi")}
    tf_wise = {}
    for tf in sorted({str(r["timeframe_minutes"]) for r in rows}):
        sub = [r for r in rows if str(r["timeframe_minutes"]) == tf]
        tf_wise[tf] = {"check": len(sub),
                       "candle_umar": agg(sub, "candle_age_seconds")}
    source_wise = {}
    for src in sorted({str(r["live_source"]) for r in rows}):
        sub = [r for r in rows if str(r["live_source"]) == src]
        source_wise[src] = {"check": len(sub),
                            "live_farq": agg(sub,
                                             "live_farq_seconds")}
    return {
        "kul_check": len(rows),
        "candle_umar_seconds": agg(rows, "candle_age_seconds"),
        "live_farq_seconds": agg(rows, "live_farq_seconds"),
        "umar_buckets": buckets, "timeframe_wise": tf_wise,
        "source_wise": source_wise, "aakhri_check": rows[-10:],
        "halat": ("data_abhi_jama_ho_raha" if len(rows) < 30 else
                  "taazgi_saboot_maujood"),
        "note": ("Candle umar scan waqt minus candle close; live "
                 "farq live ticker waqt minus candle close. "
                 "120s hadd nahi badli, sirf log hai."),
    }


def zero_entry_report(events, quality, now):
    last_entry = _parse_time(quality.get("aakhri_entry_at"))
    streak_h = _r((now - last_entry).total_seconds() / 3600.0, 2) \
        if last_entry else None
    cands = _candidates(events)
    nearest = None
    if cands:
        def rank(c):
            fails = len(c.get("failed_gates") or [])
            vol_faasa = _num(c.get("volume_faasa"))
            return (fails, vol_faasa if vol_faasa is not None
                    else 999.0)
        best = min(cands, key=rank)
        nearest = {
            "symbol": best.get("symbol"),
            "direction": best.get("direction"),
            "timeframe_minutes": best.get("timeframe_minutes"),
            "failed_gates": best.get("failed_gates"),
            "failed_labels": best.get("failed_labels"),
            "volume_ratio": best.get("volume_ratio"),
            "volume_faasa": best.get("volume_faasa"),
            "at_pkt": best.get("at_pkt"),
        }
    scans = {(e.get("slot_pkt"), e.get("timeframe_minutes"))
             for e in events}
    entry_scans = [e for e in events if e.get("entry_hui")]
    line = (f"Zero-entry streak: {streak_h} ghantay se nayi entry "
            f"nahi (aakhri entry {quality.get('aakhri_entry_at')})"
            if streak_h is not None else
            "Zero-entry streak: aakhri entry record maloom nahi")
    if nearest:
        line += (f" · sab se qareeb {nearest['symbol']} "
                 f"{nearest['direction']} {nearest['timeframe_minutes']}m"
                 f" gate {nearest['failed_labels']} se ruka, "
                 f"volume {nearest['volume_ratio']}x "
                 f"(hadd se {nearest['volume_faasa']} door)")
    return {
        "aakhri_entry_at": quality.get("aakhri_entry_at"),
        "streak_ghantay": streak_h,
        "record_shuda_scan": len(scans),
        "entry_walay_check": len(entry_scans),
        "nearest_candidate": nearest,
        "ek_satar": line,
        "note": ("Streak asal ledgers ki aakhri entry se; nearest "
                 "candidate record shuda cohort check se. Qaida "
                 "nahi badalta, sirf board hai."),
    }


# ---------------------------------------------------------------- pack
def build_pack(rows=None, quality=None, events=None, kharab=0,
               now=None) -> dict:
    now = (now or datetime.now(PKT)).astimezone(PKT)
    if rows is None:
        rows, quality = collect_trades()
    if events is None:
        events, kharab = read_events()
    quality = quality or {}
    pack = {
        "paper_only": True,
        "warning": ("Sirf farzi paisa, asal paisa/login/order kabhi "
                    "nahi. Munafa zamanat nahi."),
        "chief_faisla": ("2027-01-02 10:02 PKT Gemini HAAN walay "
                         "6 Bot ideas; baqi skip, repeat nahi."),
        "updated_at_pkt": now.isoformat(),
        "near_miss": near_miss_report(events, now),
        "cost_killer": cost_killer_report(rows, quality, now),
        "stop_faasa": stop_faasa_report(rows, quality, now),
        "volume_histogram": volume_histogram_report(events, now),
        "data_freshness": data_freshness_report(events, now),
        "zero_entry": zero_entry_report(events, quality, now),
        "data_quality": {**quality, "event_kharab_satar": kharab,
                         "event_check": len(events)},
    }
    pack["dashboard_lines"] = report_lines(pack)
    return pack


def write_snapshot(now=None, root=None) -> dict:
    base = Path(root) if root else REPO_ROOT
    rows, quality = collect_trades(base)
    events, kharab = read_events(base)
    pack = build_pack(rows, quality, events, kharab, now=now)
    dest_dir = base / "docs" / "library"
    dest_dir.mkdir(parents=True, exist_ok=True)
    targets = {"six-diary-pack.json": pack}
    for key, filename in SNAPSHOTS.items():
        targets[filename] = {
            "paper_only": True, "updated_at_pkt":
            pack["updated_at_pkt"], key: pack[key],
            "data_quality": pack["data_quality"]}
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


def _trade_line(label, b):
    return (f"{label}: band {b['band_trade']} · win {b['win']} "
            f"({_fmt(b['win_pct'], 2)}%) · lose {b['lose']} "
            f"({_fmt(b['lose_pct'], 2)}%) · net "
            f"{_fmt(b['net_pnl'], sign=True)} · expectancy "
            f"{_fmt(b['expectancy'], sign=True)} ({b['nishan']}) · "
            f"gross expectancy "
            f"{_fmt(b['gross_expectancy'], sign=True)} · kharch "
            f"{_fmt(b['costs'])} (edge ka "
            f"{_fmt(b['kharch_edge_hissa_pct'], 2)}%)")


def report_lines(pack, only=None) -> list[str]:
    lines = []
    if only in (None, "near_miss"):
        nm = pack["near_miss"]
        k = nm["kul"]
        lines.append(
            f"Near-miss diary: near-miss {k['near_miss']} · band "
            f"{k['band']} · pending {k['pending']} · win {k['win']} "
            f"({_fmt(k['win_pct'], 2)}%) · shadow net "
            f"{_fmt(k['net_pnl'], sign=True)} · expectancy "
            f"{_fmt(k['expectancy'], sign=True)} ({k['nishan']})")
        for gate, g in nm["gate_wise"].items():
            lines.append(
                f"  gate {gate}: near-miss {g['near_miss']} · band "
                f"{g['band']} · win {_fmt(g['win_pct'], 2)}% · net "
                f"{_fmt(g['net_pnl'], sign=True)} · expectancy "
                f"{_fmt(g['expectancy'], sign=True)}")
        lines.append("  " + nm["note"])
    if only in (None, "cost_killer"):
        ck = pack["cost_killer"]
        lines.append(_trade_line("Cost-killer kul", ck["kul"]))
        h = ck["hissay"]
        lines.append(
            f"  hissay: fee {_fmt(h['fee']['kul'])} (ginti "
            f"{h['fee']['ginti']}) · slippage "
            f"{_fmt(h['slippage']['kul'])} (ginti "
            f"{h['slippage']['ginti']}) · funding "
            f"{_fmt(h['funding']['kul'])} (ginti "
            f"{h['funding']['ginti']}) · hissa maloom-nahi kul "
            f"{_fmt(h['hissa_maloom_nahi_kul'])} · halat {ck['halat']}")
        lines.append(
            f"  cost ne jeet khayi: band "
            f"{ck['cost_ne_jeet_khayi']['band_trade']} · kharch "
            f"margin ka ausat "
            f"{_fmt(ck['kharch_margin_pct_ausat'], 2)}%")
    if only in (None, "stop_faasa"):
        sf = pack["stop_faasa"]
        lines.append(_trade_line("Stop-faasa kul", sf["kul"]))
        for _key, label in STOP_BUCKETS:
            lines.append("  " + _trade_line(
                label, sf["buckets"][_key]))
        lines.append(
            f"  win stop ausat "
            f"{_fmt(sf['win_stop_pct']['ausat'], 4)}% · lose stop "
            f"ausat {_fmt(sf['lose_stop_pct']['ausat'], 4)}% · "
            f"{sf['halat']}")
    if only in (None, "volume_histogram"):
        vh = pack["volume_histogram"]
        parts = " · ".join(
            f"{vh['buckets'][key]['label']} "
            f"{vh['buckets'][key]['check']} "
            f"({_fmt(vh['buckets'][key]['hissa_pct'], 2)}%)"
            for key, _ in VOL_BUCKETS)
        lines.append(f"Volume histogram: kul check "
                     f"{vh['kul_check']} · {parts} · gate pass "
                     f"hissa {_fmt(vh['gate_pass_hissa_pct'], 2)}%")
    if only in (None, "data_freshness"):
        df = pack["data_freshness"]
        lines.append(
            f"Data freshness: kul check {df['kul_check']} · candle "
            f"umar ausat {_fmt(df['candle_umar_seconds']['ausat'], 1)}s"
            f" median {_fmt(df['candle_umar_seconds']['median'], 1)}s"
            f" p95 {_fmt(df['candle_umar_seconds']['p95'], 1)}s · "
            f"live farq ausat "
            f"{_fmt(df['live_farq_seconds']['ausat'], 1)}s · buckets "
            f"{df['umar_buckets']}")
    if only in (None, "zero_entry"):
        lines.append(pack["zero_entry"]["ek_satar"])
    return lines
