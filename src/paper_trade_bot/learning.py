"""Seekhne wala loop — ghaltiyon se sabak, pattern scorecard, gate.

Chief hukm 2026-12-26 11:04 PKT: ghaltiyon se seekho, khud ko
profitable banao. Har band trade ka sabak wajah darja bandi ke
saath, pattern scorecard (simt/leverage/momentum/volume/score/
tier/session), musalsal nuqsan wala pattern shadow mein roko ya
aadha size, jeet walay pattern ko tarjeeh. Overfit hifazat:
chhota sample (config min_sample se kam) sirf note, qaida sakht
nahi. Sirf paper/shadow farzi paisa, asal order/login kabhi nahi.
Risk hadd barhana ya daily-loss naram karna is module mein nahi.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime

LESSON_LABELS = {
    "fees": "fees/costs munafa kha gayi",
    "late_entry": "late entry (momentum pehle hi tez tha)",
    "kamzor_momentum": "kamzor momentum par entry",
    "trend_against": "trend/regime ke against",
    "stop_qareeb": "stop zyada qareeb, shor par lag gaya",
    "target_door": "target door, waqt par nahi pohncha",
    "time_stop": "time-stop par band",
    "coin_quality": "coin quality/scout tier kamzor",
    "liquidation": "liquidation",
    "jeet_pattern": "jeet wala pattern",
    "deegar": "deegar wajah",
}


def lrn_cfg(config: dict) -> dict:
    return config.get("learning", {})


def _pnl(trade: dict) -> float:
    if trade.get("pnl") is not None:
        return float(trade["pnl"])
    return sum(float(p.get("pnl", 0)) for p in trade.get("partial_exits", []))


def _costs(trade: dict) -> float:
    costs = trade.get("costs") or {}
    if costs.get("total_cost") is not None:
        return float(costs["total_cost"])
    total = float(trade.get("entry_fee", 0) or 0)
    for part in trade.get("partial_exits", []):
        total += float(part.get("exit_fee", 0) or 0)
    return total


def normalize_trades(challenge: dict, experiment: dict,
                     wallet: dict) -> list[dict]:
    """Teeno shadow ledgers ki band trades ek shakal mein."""
    out = []
    for key, sleeve in sorted((experiment.get("sleeves") or {}).items()):
        for t in sleeve.get("closed_trades", []):
            out.append(_normalize(key, t))
    for t in wallet.get("closed_trades", []):
        out.append(_normalize("wallet20", t))
    for t in challenge.get("closed_trades", []):
        out.append(_normalize("challenge", t))
    out.sort(key=lambda t: t["opened_at"] or "")
    return out


def _normalize(source: str, t: dict) -> dict:
    sig = t.get("signal") or {}
    pnl = _pnl(t)
    costs = _costs(t)
    gross = t.get("gross_pnl_before_costs")
    gross = float(gross) if gross is not None else pnl + costs
    entry = float(t.get("entry_fill") or t.get("entry") or 0)
    stop = float(t.get("stop") or 0)
    target = float(t.get("target") or 0)
    direction = str(t.get("direction", "long")).lower()
    sign = 1.0 if direction == "long" else -1.0
    stop_dist = sig.get("stop_distance_pct", t.get("stop_distance_pct"))
    if stop_dist is None and entry and stop:
        stop_dist = sign * (entry - stop) / entry * 100.0
    target_dist = None
    if entry and target:
        target_dist = sign * (target - entry) / entry * 100.0
    return {
        "source": source, "symbol": t.get("symbol"),
        "direction": direction,
        "leverage": int(t.get("leverage", 1) or 1),
        "pnl": round(pnl, 6), "gross_pnl": round(gross, 6),
        "costs": round(costs, 6),
        "outcome": "win" if pnl > 0 else "lose" if pnl < 0 else "breakeven",
        "exit_reason": str(t.get("exit_reason") or
                           (t.get("partial_exits") or [{}])[-1].get(
                               "exit_reason", "")),
        "opened_at": t.get("opened_at"),
        "momentum_5m_pct": sig.get("momentum_5m_pct"),
        "volume_ratio_5m": sig.get("volume_ratio_5m"),
        "stop_distance_pct": (round(float(stop_dist), 4)
                              if stop_dist is not None else None),
        "target_distance_pct": (round(float(target_dist), 4)
                                if target_dist is not None else None),
        "score": t.get("score"), "tier": t.get("tier") or t.get("kind"),
        "regime": t.get("regime"),
        "rsi": (t.get("indicators") or {}).get("rsi"),
        "holding_minutes": t.get("holding_minutes"),
    }


def lesson_tags(t: dict, config: dict) -> list[str]:
    """Ek band trade ki wajahen (tags), saboot fields se hi."""
    cfg = lrn_cfg(config)
    tags = []
    if "liquidation" in t["exit_reason"]:
        tags.append("liquidation")
    if t["pnl"] > 0:
        tags.append("jeet_pattern")
    if t["costs"] > 0 and t["gross_pnl"] >= 0 and t["pnl"] < 0:
        tags.append("fees")
    elif t["costs"] > 0 and t["pnl"] < 0 and \
            t["costs"] >= abs(t["gross_pnl"]) * 0.5:
        tags.append("fees")
    mom = t.get("momentum_5m_pct")
    if mom is not None:
        if abs(float(mom)) > float(cfg.get("late_momentum_pct", 0.85)):
            tags.append("late_entry")
        elif abs(float(mom)) < float(cfg.get("weak_momentum_pct", 0.30)):
            tags.append("kamzor_momentum")
    if t.get("regime") == "choppy" or (t.get("rsi") or 0) > 72:
        tags.append("trend_against")
    stop_dist = t.get("stop_distance_pct")
    scalp = t["leverage"] > 1
    if stop_dist is not None and float(stop_dist) < float(
            cfg.get("close_stop_pct_scalp" if scalp
                    else "close_stop_pct_challenge", 0.35 if scalp else 1.0)):
        tags.append("stop_qareeb")
    if "time-stop" in t["exit_reason"] or "time_stop" in t["exit_reason"]:
        tags.append("time_stop")
        if t["pnl"] < 0:
            tags.append("target_door")
    if t.get("tier") in ("scout", "candidate"):
        tags.append("coin_quality")
    return tags or ["deegar"]


def primary_lesson(t: dict, config: dict) -> str:
    if t["pnl"] > 0:
        return "jeet_pattern"
    tags = lesson_tags(t, config)
    order = ["liquidation", "fees", "late_entry", "kamzor_momentum",
             "trend_against", "stop_qareeb", "time_stop", "target_door",
             "coin_quality", "jeet_pattern", "deegar"]
    for key in order:
        if key in tags:
            # Jeet par fees tag sabak nahi, jeet pattern hi asal hai
            if key == "fees" and t["pnl"] > 0:
                continue
            return key
    return "deegar"


def lesson_summary(trades: list[dict], config: dict) -> dict:
    """Wajah wise ginti + net asar (primary lesson, jama kul ke barabar)."""
    buckets: dict[str, dict] = {}
    for t in trades:
        key = primary_lesson(t, config)
        b = buckets.setdefault(key, {"closed": 0, "win": 0, "lose": 0,
                                     "net_pnl": 0.0, "costs": 0.0})
        b["closed"] += 1
        b["win"] += t["outcome"] == "win"
        b["lose"] += t["outcome"] == "lose"
        b["net_pnl"] = round(b["net_pnl"] + t["pnl"], 6)
        b["costs"] = round(b["costs"] + t["costs"], 6)
    return dict(sorted(buckets.items(), key=lambda kv: kv[1]["net_pnl"]))


def _band(value, edges: list[tuple[float, str]], na="na") -> str:
    if value is None:
        return na
    v = abs(float(value))
    for edge, label in edges:
        if v < edge:
            return label
    return edges[-1][1].replace("<", ">=", 1) if edges else na


def momentum_band(mom) -> str:
    if mom is None:
        return "na"
    v = abs(float(mom))
    return "<0.30" if v < 0.30 else "0.30-0.60" if v < 0.60 else "0.60-0.85"


def volume_band(vol) -> str:
    if vol is None:
        return "na"
    v = float(vol)
    return "<2" if v < 2 else "2-4" if v < 4 else ">4"


def score_band(score) -> str:
    if score is None:
        return "na"
    return "<80" if score < 80 else "80-85" if score < 85 else "85+"


def session_band(opened_at) -> str:
    try:
        hour = datetime.fromisoformat(str(opened_at)).hour
    except (TypeError, ValueError):
        return "na"
    return ("raat_00-06" if hour < 6 else "subha_06-12" if hour < 12
            else "din_12-18" if hour < 18 else "shaam_18-24")


def pattern_keys(t: dict) -> dict[str, str]:
    return {
        "simt": t["direction"],
        "leverage": f"{t['leverage']}x",
        "momentum": momentum_band(t.get("momentum_5m_pct")),
        "volume": volume_band(t.get("volume_ratio_5m")),
        "score": score_band(t.get("score")),
        "tier": str(t.get("tier") or "na"),
        "session": session_band(t.get("opened_at")),
        "source": t["source"],
    }


def _stats(rows: list[dict]) -> dict:
    closed = len(rows)
    win = sum(r["outcome"] == "win" for r in rows)
    lose = sum(r["outcome"] == "lose" for r in rows)
    net = round(sum(r["pnl"] for r in rows), 6)
    return {"closed": closed, "win": win, "lose": lose,
            "breakeven": closed - win - lose, "net_pnl": net,
            "expectancy": round(net / closed, 6) if closed else 0.0,
            "win_rate_pct": round(win / closed * 100, 1) if closed else 0.0,
            "costs": round(sum(r["costs"] for r in rows), 6)}


def pattern_scorecard(trades: list[dict]) -> dict:
    """Har dimension ke har pattern ka win/lose/net/expectancy."""
    grouped: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(list))
    for t in trades:
        for dim, key in pattern_keys(t).items():
            grouped[dim][key].append(t)
    return {dim: {key: _stats(rows) for key, rows in
                  sorted(groups.items(), key=lambda kv: kv[0])}
            for dim, groups in grouped.items()}


def pattern_decisions(scorecard: dict, config: dict) -> dict:
    """Musalsal nuqsan pattern: block/half; jeet: tarjeeh; chhota: note.

    Overfit hifazat: min_sample se kam band par koi sakhti nahi.
    Block sirf tab jab win_rate bhi kam ho; warna aadha size.
    """
    cfg = lrn_cfg(config)
    min_sample = int(cfg.get("min_sample", 5))
    block_win_rate = float(cfg.get("block_win_rate_pct", 20.0))
    decisions = {}
    for dim, groups in scorecard.items():
        for key, s in groups.items():
            if key == "na":
                action = "note"
            elif s["closed"] < min_sample:
                action = "note_chhota_sample"
            elif s["net_pnl"] < 0 and s["win_rate_pct"] <= block_win_rate:
                action = "block"
            elif s["net_pnl"] < 0 and s["expectancy"] <= float(
                    cfg.get("half_expectancy_max", -0.50)):
                # Har manfi pattern aadha karna sab kuch rok dega;
                # aadha sirf woh jahan per-trade nuqsan gehra ho.
                action = "half_size"
            elif s["net_pnl"] > 0:
                action = "tarjeeh"
            else:
                action = "note"
            decisions[f"{dim}:{key}"] = {**s, "action": action}
    return decisions


# Gate mein sirf woh dimensions jo signal par pehle se maloom hain
# aur jin par amal mehfooz hai. Source/session sirf report ke liye.
GATE_DIMENSIONS = ("momentum", "volume")


def learning_gate(signal: dict, decisions: dict, config: dict) -> dict:
    """Signal par seekha hua gate: block / half_size / allow + tarjeeh.

    Momentum kamzor band block, volume zyada band half-size jaisay
    faislay scorecard se aatay hain, hardcode nahi — sample barhnay
    par faisla khud badal sakta hai.
    """
    keys = {"momentum": momentum_band(signal.get("momentum_5m_pct")),
            "volume": volume_band(signal.get("volume_ratio_5m"))}
    reasons, action, priority = [], "allow", 0.0
    for dim in GATE_DIMENSIONS:
        d = decisions.get(f"{dim}:{keys[dim]}")
        if not d:
            continue
        priority += d["expectancy"]
        if d["action"] == "block":
            action = "block"
            reasons.append(
                f"seekha pattern {dim} {keys[dim]}: band {d['closed']} "
                f"win {d['win']} lose {d['lose']} net {d['net_pnl']:+.4f} "
                "— shadow mein roka gaya")
        elif d["action"] == "half_size" and action != "block":
            action = "half_size"
            reasons.append(
                f"seekha pattern {dim} {keys[dim]}: band {d['closed']} "
                f"net {d['net_pnl']:+.4f} — aadha size")
        elif d["action"] == "tarjeeh":
            reasons.append(
                f"jeet pattern {dim} {keys[dim]}: band {d['closed']} "
                f"net {d['net_pnl']:+.4f} — tarjeeh")
    return {"action": action, "reasons": reasons,
            "priority": round(priority, 6), "pattern_keys": keys}


def build_learning(challenge: dict, experiment: dict, wallet: dict,
                   config: dict) -> dict:
    trades = normalize_trades(challenge, experiment, wallet)
    scorecard = pattern_scorecard(trades)
    decisions = pattern_decisions(scorecard, config)
    total = _stats(trades)
    lessons = lesson_summary(trades, config)
    worst = min(lessons.items(), key=lambda kv: kv[1]["net_pnl"],
                default=(None, {}))
    blocked = [k for k, d in decisions.items() if d["action"] == "block"]
    half = [k for k, d in decisions.items() if d["action"] == "half_size"]
    sabak = (
        f"Seekha sabak: sab se bara nuqsan {worst[0]} se "
        f"({worst[1].get('closed', 0)} band, net "
        f"{worst[1].get('net_pnl', 0):+.4f}); kul costs "
        f"{total['costs']:.4f} USDT; rukay pattern "
        f"{', '.join(blocked) or 'koi nahi'}, aadha size "
        f"{', '.join(half) or 'koi nahi'}.")
    return {"total": total, "lessons": lessons, "scorecard": scorecard,
            "decisions": decisions, "sabak_satar": sabak,
            "trades": trades}


def render_learning_report(learning: dict) -> str:
    t = learning["total"]
    lines = [
        "# Seekhne Wala Loop (shadow, farzi paisa)",
        f"Kul band {t['closed']} win {t['win']} lose {t['lose']} "
        f"breakeven {t['breakeven']} net {t['net_pnl']:+.4f} USDT "
        f"expectancy {t['expectancy']:+.4f} costs {t['costs']:.4f}",
        "", "## Sabak wajah wise (primary lesson)",
    ]
    for key, b in learning["lessons"].items():
        lines.append(
            f"- {key} ({LESSON_LABELS.get(key, key)}): band {b['closed']} "
            f"win {b['win']} lose {b['lose']} net {b['net_pnl']:+.4f} "
            f"costs {b['costs']:.4f}")
    lines += ["", "## Pattern scorecard + faisla"]
    for dim, groups in learning["scorecard"].items():
        for key, s in groups.items():
            d = learning["decisions"][f"{dim}:{key}"]
            lines.append(
                f"- {dim} {key}: band {s['closed']} win {s['win']} "
                f"lose {s['lose']} win-rate {s['win_rate_pct']}% "
                f"net {s['net_pnl']:+.4f} expectancy "
                f"{s['expectancy']:+.4f} -> {d['action']}")
    lines += ["", learning["sabak_satar"],
              "Note: ek hi signal kai ledgers mein ginna jata hai "
              "(correlated sample); chhota sample sirf note hai, "
              "qaida sakht nahi. Sirf farzi paisa."]
    return "\n".join(lines)
