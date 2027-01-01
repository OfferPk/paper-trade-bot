"""Liquidity-sweep 60m: live scanner vs backtest signal barabari.

Claude CFO 2027-01-01 09:33 PKT (QAIDON KE ANDAR): mehfooz candles
par, network band, live danger-signal function candle-ba-candle
chalao jaisay live scan har band 60m candle par chalta hai, aur
signal time/side/stop/target backtest (danger backtest raasta, jo
sweep_unseen bhi istemal karta hai) se milao. Unexplained farq 0
hona chahiye; farq aaye to pehli farq row exact, tareef dheeli
karke PASS nahi. Sirf farzi/paper; entry qaida nahi badalta,
sweep shadow-mushahida hi rehta hai, size nahi barhta.

Live raasta jo yahan dohraaya gaya hai (cli.fetch_tf +
danger_skills.scan_shadow):
- har scan par aakhri 320 band 60m candles (fetch limit=320,
  incomplete candle gir jati hai), indicators usi 320-window par;
- scan_shadow len<212 par coin chhor deta hai;
- signal_for(..., live=True) aakhri band candle par;
- live entry live-ticker qeemat par hoti hai, jo offline mehfooz
  candles se dobara nahi ban sakti. Is liye stop/target ka exact
  muqabla ek mushtarka entry bunyaad (agli candle open, jo
  backtest entry hai) par hota hai, aur signal-close se agli-open
  ka farq alag structural field mein ginna jata hai — chhupaya
  nahi jata.

Backtest raasta: poori series par indicators, signal_for(live=
False) har candle i (i+1 lazmi), phir danger_skills.backtest ka
walk (overlap par exit_idx+1 tak jump, haar ke baad flip 240m /
revenge 120m cooldown). Walk ki classification yahan mirror
hoti hai taake har backtest signal trade/overlap/cooldown mein
ginna jaye; jo na ginna jaye woh unexplained hai.

Explained farq sirf do qism ke hain, dono ginay jatay hain:
1. stop_dist ka bohat chhota farq: ATR Wilder smoothing 320-
   window mein dobara seed hoti hai, poori series mein nahi;
   farq (13/14)^candles ki raftaar se ghata hai. Nisbi farq
   1e-9 se oopar ho to unexplained ginna jata hai.
2. Sarhadi candle: backtest i=210 par signal de sakta hai jahan
   live window 211<212 hai; live aakhri candle par signal de
   sakta hai jahan backtest ke paas agli candle nahi.
Presence/side ka koi bhi aur farq unexplained hai.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone

from .danger_skills import backtest, signal_for
from .reset import aggregate
from .sweep_unseen import COINS, normalize_candles
from .trader_strategies import _indicators

SKILL = "liquidity_sweep_divergence"
TF_MINUTES = 60
LIVE_WINDOW = 320          # cli.fetch_tf limit
LIVE_MIN_CANDLES = 212     # scan_shadow gate
STOP_DIST_EXPLAINED_REL = 1e-9


def live_signal_at(candles60, i):
    """Ek band candle i par live scan wala signal (ya None)."""
    window = candles60[max(0, i - (LIVE_WINDOW - 1)):i + 1]
    if len(window) < LIVE_MIN_CANDLES:
        return None
    ind = _indicators(window)
    return signal_for(SKILL, window, ind, len(window) - 1, live=True)


def live_signals(candles60):
    """Har band candle par live scan dohrao: {index: signal}."""
    out = {}
    for i in range(len(candles60)):
        sig = live_signal_at(candles60, i)
        if sig:
            out[i] = sig
    return out


def backtest_signals(candles60):
    """Poori series indicators par backtest-mode signal har candle."""
    ind = _indicators(candles60)
    out = {}
    for i in range(len(candles60)):
        sig = signal_for(SKILL, candles60, ind, i, live=False)
        if sig:
            out[i] = sig
    return out


def _stop_target(entry, sig):
    sign = 1.0 if sig["direction"] == "long" else -1.0
    return (entry - sign * sig["stop_dist"],
            entry + sign * sig["stop_dist"] * sig["rr"])


def compare_signal_dicts(symbol, candles60, live, bt):
    """Live vs backtest signal dicts ka exact muqabla.

    Wapsi: mismatch rows (har qism), gintee, stop/target mushtarka
    entry (agli open) par, entry-bunyaad structural farq.
    """
    n = len(candles60)
    rows = []
    counts = {"only_live": 0, "only_backtest": 0, "direction": 0,
              "stop_dist": 0, "stop_dist_unexplained": 0, "rr": 0,
              "hold_hours": 0, "boundary_only_live": 0,
              "boundary_only_backtest": 0}
    max_rel = 0.0
    stop_target_exact = stop_target_diff = 0
    max_stop_diff = max_target_diff = 0.0
    close_vs_next_open_diff = 0
    max_close_next_open_rel = 0.0

    def row(i, kind, lv, bv, explained):
        entry = (float(candles60[i + 1]["open"]) if i + 1 < n else None)
        r = {"symbol": symbol, "signal_idx": i,
             "signal_open_ms": candles60[i].get("open_time_ms"),
             "kind": kind, "explained": explained,
             "live": lv, "backtest": bv,
             "common_entry_next_open": entry}
        if entry is not None and lv:
            r["live_stop"], r["live_target"] = _stop_target(entry, lv)
        if entry is not None and bv:
            r["backtest_stop"], r["backtest_target"] = \
                _stop_target(entry, bv)
        return r

    for i in sorted(set(live) | set(bt)):
        lv, bv = live.get(i), bt.get(i)
        if lv and bv:
            if lv["direction"] != bv["direction"]:
                counts["direction"] += 1
                rows.append(row(i, "direction", lv, bv, False))
            if lv["stop_dist"] != bv["stop_dist"]:
                rel = abs(lv["stop_dist"] - bv["stop_dist"]) \
                    / bv["stop_dist"]
                max_rel = max(max_rel, rel)
                explained = rel <= STOP_DIST_EXPLAINED_REL
                counts["stop_dist"] += 1
                if not explained:
                    counts["stop_dist_unexplained"] += 1
                rows.append(row(i, "stop_dist", lv, bv, explained))
            if lv["rr"] != bv["rr"]:
                counts["rr"] += 1
                rows.append(row(i, "rr", lv, bv, False))
            if lv["hold_hours"] != bv["hold_hours"]:
                counts["hold_hours"] += 1
                rows.append(row(i, "hold_hours", lv, bv, False))
            if i + 1 < n:
                entry = float(candles60[i + 1]["open"])
                ls, lt = _stop_target(entry, lv)
                bs, btgt = _stop_target(entry, bv)
                if ls == bs and lt == btgt:
                    stop_target_exact += 1
                else:
                    stop_target_diff += 1
                    max_stop_diff = max(max_stop_diff, abs(ls - bs))
                    max_target_diff = max(max_target_diff,
                                          abs(lt - btgt))
                close = float(candles60[i]["close"])
                if close != entry:
                    close_vs_next_open_diff += 1
                    max_close_next_open_rel = max(
                        max_close_next_open_rel,
                        abs(entry - close) / close)
        elif lv:
            boundary = (i == n - 1)
            counts["only_live"] += 1
            if boundary:
                counts["boundary_only_live"] += 1
            rows.append(row(i, "only_live", lv, None, boundary))
        else:
            boundary = (i + 1 < LIVE_MIN_CANDLES)
            counts["only_backtest"] += 1
            if boundary:
                counts["boundary_only_backtest"] += 1
            rows.append(row(i, "only_backtest", None, bv, boundary))

    unexplained = [r for r in rows if not r["explained"]]
    return {
        "counts": counts,
        "mismatch_rows": rows,
        "unexplained_rows": unexplained,
        "max_stop_dist_rel_diff": max_rel,
        "stop_target_common_entry": {
            "exact": stop_target_exact, "diff": stop_target_diff,
            "max_abs_stop_diff": max_stop_diff,
            "max_abs_target_diff": max_target_diff},
        "entry_basis_structural": {
            "signals_close_ne_next_open": close_vs_next_open_diff,
            "max_close_to_next_open_rel": max_close_next_open_rel,
            "note": "live entry live-ticker par hai, offline dobara "
                    "nahi banti; stop/target mushtarka agli-open "
                    "bunyaad par milaye gaye"},
    }


def classify_backtest_signals(candles60, bt, trades):
    """Backtest walk mirror: har signal trade/overlap/cooldown.

    danger_skills.backtest ke qaiday: i=210 se, cooldown flip
    240m/revenge 120m, trade ke baad i=exit_idx+1. Trade na mile
    ya signal na ginna jaye to unexplained.
    """
    n = len(candles60)
    flip = max(1, int(240 / TF_MINUTES))
    revenge = max(1, int(120 / TF_MINUTES))
    trade_by_entry_ms = {t.get("opened_at_ms"): t for t in trades}
    classes = {}
    unexplained = []
    evaluated = 0
    last_loss = None
    i = 210
    while i < n - 1:
        sig = bt.get(i)
        if sig is None:
            i += 1
            continue
        evaluated += 1
        if last_loss and ((sig["direction"] != last_loss[1]
                           and i - last_loss[0] < flip)
                          or i - last_loss[0] < revenge):
            classes[i] = "cooldown_skip"
            i += 1
            continue
        trade = trade_by_entry_ms.get(
            candles60[i + 1].get("open_time_ms"))
        if trade is None:
            classes[i] = "unexplained_no_trade"
            unexplained.append({"signal_idx": i,
                                "kind": "unexplained_no_trade"})
            i += 1
            continue
        exit_idx = i + int(trade["holding_minutes"]) // TF_MINUTES
        classes[i] = "trade"
        for j in bt:
            if i < j <= exit_idx and j not in classes:
                classes[j] = "overlap_skip"
        if trade["pnl"] < 0:
            last_loss = (exit_idx, sig["direction"])
        i = exit_idx + 1
    for j in bt:
        if j not in classes:
            classes[j] = "unexplained_unclassified"
            unexplained.append({"signal_idx": j,
                                "kind": "unexplained_unclassified"})
    counts = defaultdict(int)
    for c in classes.values():
        counts[c] += 1
    return {"classes": {str(k): v for k, v in sorted(classes.items())},
            "counts": dict(counts), "evaluated_signals": evaluated,
            "unexplained": unexplained}


def compare_coin(symbol, candles60):
    live = live_signals(candles60)
    bt = backtest_signals(candles60)
    result = backtest(SKILL, candles60, TF_MINUTES)
    cmp_ = compare_signal_dicts(symbol, candles60, live, bt)
    cls = classify_backtest_signals(candles60, bt, result["trades"])
    walk_signals_match = (cls["evaluated_signals"]
                          == result["signals"])
    return {
        "symbol": symbol,
        "candles60": len(candles60),
        "first_open_ms": (candles60[0].get("open_time_ms")
                          if candles60 else None),
        "last_open_ms": (candles60[-1].get("open_time_ms")
                         if candles60 else None),
        "live_signals": len(live),
        "backtest_signals_all_candles": len(bt),
        "backtest_signals_walk_evaluated": result["signals"],
        "backtest_trades": len(result["trades"]),
        "backtest_win": sum(1 for t in result["trades"]
                            if t["pnl"] > 0),
        "backtest_lose": sum(1 for t in result["trades"]
                             if t["pnl"] < 0),
        "backtest_net": round(sum(t["pnl"] for t in result["trades"]),
                              6),
        "comparison": cmp_,
        "classification": cls,
        "walk_signals_match": walk_signals_match,
        "unexplained": (len(cmp_["unexplained_rows"])
                        + len(cls["unexplained"])
                        + (0 if walk_signals_match else 1)),
    }


def _compare_coin_star(args):
    coin, rows = args
    c60 = (aggregate(normalize_candles(rows, coin), 4) if rows else [])
    return coin, compare_coin(coin, c60)


def run_equivalence(candles15_by_coin, workers=1):
    """Seen candles (15m rows) par 10 coin 60m barabari jaanch.

    workers>1 par coin parallel chaltay hain; hisaab aur tartib
    bilkul wahi (COINS tartib), sirf waqt bachta hai.
    """
    jobs = [(coin, candles15_by_coin.get(coin) or [])
            for coin in COINS]
    if workers and workers > 1:
        from concurrent.futures import ProcessPoolExecutor
        with ProcessPoolExecutor(max_workers=workers) as pool:
            per_coin = dict(pool.map(_compare_coin_star, jobs))
    else:
        per_coin = dict(map(_compare_coin_star, jobs))
    per_coin = {coin: per_coin[coin] for coin in COINS}
    totals = {
        "coins": len(COINS),
        "live_signals": sum(p["live_signals"]
                            for p in per_coin.values()),
        "backtest_signals_all_candles": sum(
            p["backtest_signals_all_candles"]
            for p in per_coin.values()),
        "backtest_signals_walk_evaluated": sum(
            p["backtest_signals_walk_evaluated"]
            for p in per_coin.values()),
        "backtest_trades": sum(p["backtest_trades"]
                               for p in per_coin.values()),
        "backtest_win": sum(p["backtest_win"]
                            for p in per_coin.values()),
        "backtest_lose": sum(p["backtest_lose"]
                             for p in per_coin.values()),
        "backtest_net": round(sum(p["backtest_net"]
                                  for p in per_coin.values()), 6),
        "unexplained_mismatches": sum(p["unexplained"]
                                      for p in per_coin.values()),
        "max_stop_dist_rel_diff": max(
            (p["comparison"]["max_stop_dist_rel_diff"]
             for p in per_coin.values()), default=0.0),
    }
    for key in ("only_live", "only_backtest", "direction",
                "stop_dist", "stop_dist_unexplained", "rr",
                "hold_hours", "boundary_only_live",
                "boundary_only_backtest"):
        totals[key] = sum(p["comparison"]["counts"][key]
                          for p in per_coin.values())
    for key in ("trade", "overlap_skip", "cooldown_skip"):
        totals[f"class_{key}"] = sum(
            p["classification"]["counts"].get(key, 0)
            for p in per_coin.values())
    all_rows = [r for p in per_coin.values()
                for r in p["comparison"]["mismatch_rows"]]
    all_rows.sort(key=lambda r: (r["signal_open_ms"] or 0,
                                 r["symbol"], r["signal_idx"]))
    unexplained_rows = [r for r in all_rows if not r["explained"]]
    presence_exact = (totals["only_live"] == 0
                      and totals["only_backtest"] == 0
                      and totals["direction"] == 0)
    if totals["unexplained_mismatches"] == 0 and presence_exact:
        verdict = ("BARABAR presence/side exact; stop/target "
                   "mushtarka entry par seeding farq ke saath "
                   f"(max nisbi {totals['max_stop_dist_rel_diff']:.3e}); "
                   "unexplained 0")
    else:
        verdict = ("BARABAR NAHI: unexplained "
                   f"{totals['unexplained_mismatches']}, "
                   f"only_live {totals['only_live']}, "
                   f"only_backtest {totals['only_backtest']}, "
                   f"direction {totals['direction']}")
    return {"paper_only": True, "skill": SKILL,
            "timeframe_minutes": TF_MINUTES,
            "live_window_candles": LIVE_WINDOW,
            "live_min_candles": LIVE_MIN_CANDLES,
            "network": "band (mehfooz candles, koi fetch nahi)",
            "entry_rule_changed": False,
            "totals": totals, "verdict": verdict,
            "first_mismatch_row": all_rows[0] if all_rows else None,
            "first_unexplained_row": (unexplained_rows[0]
                                      if unexplained_rows else None),
            "per_coin": per_coin}


def net_by_month_coin_top5(trade_rows):
    """An-dekha saal diagnostic jadwal: mahina/coin/top-5.

    Sirf tafseel hai — coin nikalna ya setting badalna is se
    nahi hota. Mahina entry (opened_at_ms) ke UTC mahinay se.
    """
    by_month = defaultdict(list)
    by_coin = defaultdict(list)
    by_month_coin = defaultdict(list)
    for r in trade_rows:
        month = datetime.fromtimestamp(
            r["opened_at_ms"] / 1000, tz=timezone.utc).strftime("%Y-%m")
        by_month[month].append(r)
        by_coin[r["symbol"]].append(r)
        by_month_coin[(month, r["symbol"])].append(r)

    def agg(rows):
        return {"trades": len(rows),
                "win": sum(1 for r in rows if r["pnl"] > 0),
                "lose": sum(1 for r in rows if r["pnl"] < 0),
                "net": round(sum(r["pnl"] for r in rows), 6),
                "gross": round(sum(r["gross_pnl"] for r in rows), 6),
                "costs": round(sum(r["costs"] for r in rows), 6),
                "net_r_sum": round(sum(r["net_r"] for r in rows), 6)}

    months = {m: agg(by_month[m]) for m in sorted(by_month)}
    coins = {c: agg(by_coin[c]) for c in sorted(by_coin)}
    matrix = {}
    for (m, c) in sorted(by_month_coin):
        matrix.setdefault(m, {})[c] = agg(by_month_coin[(m, c)])
    ranked = sorted(trade_rows, key=lambda r: (-r["pnl"],
                                               r["opened_at_ms"],
                                               r["symbol"]))
    top5, bottom5 = ranked[:5], ranked[-5:][::-1]
    net = round(sum(r["pnl"] for r in trade_rows), 6)
    top5_net = round(sum(r["pnl"] for r in top5), 6)
    return {
        "diagnostic_only": True,
        "month_basis": "entry opened_at_ms UTC mahina",
        "trades": len(trade_rows), "net": net,
        "by_month": months, "by_coin": coins,
        "by_month_coin": matrix,
        "months_positive": sum(1 for v in months.values()
                               if v["net"] > 0),
        "months_negative": sum(1 for v in months.values()
                               if v["net"] < 0),
        "best_month": max(months, key=lambda m: months[m]["net"]),
        "worst_month": min(months, key=lambda m: months[m]["net"]),
        "best_coin": max(coins, key=lambda c: coins[c]["net"]),
        "worst_coin": min(coins, key=lambda c: coins[c]["net"]),
        "top5": top5, "bottom5": bottom5,
        "top5_net": top5_net,
        "net_without_top5": round(net - top5_net, 6),
        "top5_share_of_net": (top5_net / net if net else None),
        "note": "sirf tafseel; koi coin nahi nikala, koi setting "
                "nahi badli, an-dekha saal dobara nahi chalaya",
    }
