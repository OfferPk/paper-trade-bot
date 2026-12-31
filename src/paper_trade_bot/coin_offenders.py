"""Coin-wise repeat-offender list — sirf report, trade qaida nahi.

Chief hukm 2026-12-31 23:11 PKT (23:01 hourly idea): kis coin par
signal bar bar rukta hai ya nuqsan zyada hai, us ki list banao.

Core: har coin ke band trade (band/win/lose/net) aur rukay huay
signal ki ginti ek jagah, taake repeat offender saaf dikhe.
Band trade session diary walay asal ledgers se aatay hain (daily
target aur $1000 portfolio mirror duplicate kul mein nahi).
Rukay signal wallet/leverage/challenge/sympathy/cohort logs se
aatay hain aur ek hi candle/signal ki duplicate satrein ek
unique event ginni jati hain, sources alag darj rehtay hain.

Enhancements:
1. Offender score sirf tartib ke liye: kul nuqsan ka hissa % +
   kul rukay signal ka hissa % (qaida/ban nahi).
2. Ruknay ki wajah category wise (cost, volume, rozana hadd,
   khuli trade, tasdeeq, momentum waghera) + top asal wajah.
3. Source, direction aur timeframe wise breakdown har coin par.
4. Expectancy, profit factor, win %, costs, ausat jeet/haar.
5. Sample/evidence label, dedupe/data-quality ginti, atomic
   dashboard snapshot; fail ho to scan kabhi nahi rukta.

Koi gate, volume, 120-second hadd, entry, exit, sizing, coin
ban ya risk qaida nahi badalta. Sirf farzi paisa; asal
paisa/login/order ka koi rasta yahan nahi.
"""
from __future__ import annotations

import json
import os
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .session_diary import collect_trades

PKT = timezone(timedelta(hours=5))
REPO_ROOT = Path(__file__).resolve().parents[2]
MIN_BAND_EVIDENCE = 10
MIN_BLOCKED_REPEAT = 20

REASON_CATEGORIES = (
    ("rozana_hadd", ("rozana", "daily")),
    ("khuli_trade_capacity", ("khuli trade", "capacity", "pehle se khuli")),
    ("cost_fees", ("cost", "fees", "friction", "target faasla")),
    ("volume", ("volume", "scout")),
    ("cross_exchange_tasdeeq", ("tasdeeq", "cross", "confirm")),
    ("momentum_learning", ("momentum", "learning", "anti-chase", "chase")),
    ("liquidation_stop", ("liquidation", "stop")),
    ("cohort_gates", ("cohort gates", "gates pass nahi")),
    ("score", ("score", "80+")),
)


def snapshot_path() -> Path:
    override = os.environ.get("PAPER_COIN_OFFENDERS_SNAPSHOT")
    if override:
        return Path(override)
    return REPO_ROOT / "docs" / "library" / "coin-offenders.json"


def _read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def reason_category(reason: str) -> str:
    text = str(reason or "").lower()
    for category, needles in REASON_CATEGORIES:
        if any(needle in text for needle in needles):
            return category
    return "deegar"


def _reasons(raw) -> list[str]:
    if isinstance(raw, (list, tuple)):
        return [str(item) for item in raw if str(item).strip()]
    if raw:
        return [str(raw)]
    return []


def collect_blocked(root: Path | None = None) -> tuple[list[dict], dict]:
    """Rukay signal unique events; duplicate satar ek event."""
    base = Path(root) if root else REPO_ROOT
    data = base / "data"
    events: dict[str, dict] = {}
    quality = {"raw_record": 0, "duplicate_chhoray": 0,
               "kharab_record": 0, "source_files": Counter()}

    def add(symbol, at, source, reasons, direction=None,
            timeframe=None, candle_ms=None):
        symbol = str(symbol or "").strip().upper()
        if not symbol:
            quality["kharab_record"] += 1
            return
        quality["raw_record"] += 1
        quality["source_files"][source] += 1
        if candle_ms:
            key = f"{symbol}:{candle_ms}"
        else:
            key = f"{symbol}:{str(at)[:16]}:{timeframe or ''}"
        reasons = _reasons(reasons) or ["wajah darj nahi"]
        if key in events:
            quality["duplicate_chhoray"] += 1
            event = events[key]
            if source not in event["sources"]:
                event["sources"].append(source)
            for reason in reasons:
                if reason not in event["reasons"]:
                    event["reasons"].append(reason)
            return
        events[key] = {
            "symbol": symbol, "at": str(at or ""), "sources": [source],
            "direction": (str(direction).lower()
                          if direction in ("long", "short") else None),
            "timeframe_minutes": timeframe,
            "reasons": reasons,
            "categories": sorted({reason_category(r) for r in reasons}),
            "paper_only": True,
        }

    wallet = _read_json(data / "wallet_20.json")
    for row in wallet.get("signal_log") or []:
        if isinstance(row, dict) and not row.get("opened"):
            add(row.get("symbol"), row.get("at"), "wallet_20",
                row.get("reasons"), row.get("direction"), 5,
                row.get("candle_open_time_ms"))

    leverage = _read_json(data / "leverage_experiment.json")
    for row in leverage.get("signal_log") or []:
        if not isinstance(row, dict):
            continue
        skipped = _reasons(row.get("skipped_reasons"))
        if not row.get("passed") or skipped:
            add(row.get("symbol"), row.get("at"), "leverage",
                skipped or ["passed nahi"], row.get("direction"), 5,
                row.get("candle_open_time_ms"))

    challenge = _read_json(data / "challenge_10_to_100.json")
    for row in challenge.get("rejected_counterfactual_log") or []:
        if isinstance(row, dict):
            add(row.get("symbol"), row.get("recorded_at"), "challenge",
                row.get("reject_reasons") or "challenge reject", "long",
                60, row.get("candle_open_time_ms"))
    for row in challenge.get("scout_volume_rejected_log") or []:
        if isinstance(row, dict):
            add(row.get("symbol"), row.get("recorded_at"),
                "challenge_scout_volume",
                row.get("rejection_reason") or "scout volume reject",
                "long", 60, row.get("candle_open_time_ms"))
    for row in challenge.get("capacity_blocked_log") or []:
        if isinstance(row, dict):
            add(row.get("symbol"), row.get("recorded_at"),
                "challenge_capacity",
                row.get("block_reason") or "capacity blocked", "long",
                60, row.get("candle_open_time_ms"))
    for row in challenge.get("eligible_skip_log") or []:
        if isinstance(row, dict):
            add(row.get("symbol"), row.get("at"), "challenge_skip",
                row.get("reason"), "long", 60,
                row.get("candle_open_time_ms"))

    sympathy = _read_json(data / "sympathy.json")
    for scan in sympathy.get("scan_log") or []:
        if not isinstance(scan, dict):
            continue
        for decision in scan.get("decisions") or []:
            if isinstance(decision, dict) and not decision.get("approved"):
                add(decision.get("symbol"), scan.get("at"), "sympathy",
                    decision.get("reasons"), None,
                    scan.get("timeframe_minutes"))

    cohorts = _read_json(data / "cohorts.json")
    for label, ledger in (cohorts.get("cohorts") or {}).items():
        if not isinstance(ledger, dict):
            continue
        minutes = {"15m": 15, "30m": 30, "60m": 60}.get(label)
        for row in ledger.get("signal_log") or []:
            if isinstance(row, dict) and not row.get("opened"):
                add(row.get("symbol"), row.get("at"), f"cohort_{label}",
                    row.get("reasons"), row.get("direction"), minutes)

    rows = sorted(events.values(), key=lambda row: row["at"])
    for row in rows:
        row["categories"] = sorted(
            {reason_category(r) for r in row["reasons"]})
    quality["source_files"] = dict(quality["source_files"])
    quality["unique_event"] = len(rows)
    return rows, quality


def _coin_stats(symbol: str, trades: list[dict], blocked: list[dict],
                kul_nuqsan: float, kul_blocked: int) -> dict:
    band = len(trades)
    wins = [t for t in trades if t["outcome"] == "win"]
    losses = [t for t in trades
              if t["outcome"] in ("lose", "liquidation")]
    net = round(sum(t["pnl"] for t in trades), 6)
    gross = round(sum(t["gross_pnl"] for t in trades), 6)
    costs = round(sum(t["costs"] for t in trades), 6)
    profit = sum(t["pnl"] for t in trades if t["pnl"] > 0)
    loss = -sum(t["pnl"] for t in trades if t["pnl"] < 0)
    nuqsan_hissa = round(loss / kul_nuqsan * 100, 1) if kul_nuqsan else 0.0
    blocked_hissa = (round(len(blocked) / kul_blocked * 100, 1)
                     if kul_blocked else 0.0)
    categories = Counter(cat for event in blocked
                         for cat in event["categories"])
    raw_reasons = Counter(reason for event in blocked
                          for reason in event["reasons"])
    return {
        "symbol": symbol,
        "band": band, "win": len(wins), "lose": len(losses),
        "breakeven": sum(1 for t in trades
                         if t["outcome"] == "breakeven"),
        "liquidation": sum(1 for t in trades
                           if t["outcome"] == "liquidation"),
        "win_ratio_pct": round(len(wins) / band * 100, 1) if band else None,
        "net_pnl": net, "gross_pnl": gross, "costs": costs,
        "expectancy": round(net / band, 6) if band else None,
        "ausat_jeet": round(profit / len(wins), 6) if wins else None,
        "ausat_haar": round(-loss / len(losses), 6) if losses else None,
        "profit_factor": round(profit / loss, 4) if loss else None,
        "kul_nuqsan_ka_hissa_pct": nuqsan_hissa,
        "rukay_signal": len(blocked),
        "kul_rukay_ka_hissa_pct": blocked_hissa,
        "offender_score": round(nuqsan_hissa + blocked_hissa, 1),
        "wajah_category_wise": dict(categories.most_common()),
        "top_wajah": [{"wajah": re.sub(r"\s+", " ", reason)[:140],
                       "ginti": count}
                      for reason, count in raw_reasons.most_common(3)],
        "source_wise_band": dict(Counter(
            t["source"] for t in trades).most_common()),
        "source_wise_rukay": dict(Counter(
            source for event in blocked
            for source in event["sources"]).most_common()),
        "direction_wise_band": dict(Counter(
            t["direction"] for t in trades).most_common()),
        "timeframe_wise_band": dict(Counter(
            str(t["timeframe_minutes"]) for t in trades).most_common()),
        "aakhri_ruka_signal_at": blocked[-1]["at"] if blocked else None,
        "sample_halat": (
            "behtar_sample" if band >= MIN_BAND_EVIDENCE
            else "ibtidai_sample" if band >= 5
            else "kam_sample" if band else "band_trade_nahi"),
        "repeat_ishara": (
            "bar_bar_rukta_ishara"
            if len(blocked) >= MIN_BLOCKED_REPEAT else "aam"),
    }


def build_list(trades: list[dict] | None = None,
               blocked: list[dict] | None = None,
               quality: dict | None = None,
               now: datetime | None = None,
               root: Path | None = None) -> dict:
    trade_quality = {}
    if trades is None:
        trades, trade_quality = collect_trades(root)
    if blocked is None:
        blocked, blocked_quality = collect_blocked(root)
        quality = quality or blocked_quality
    at = (now or datetime.now(PKT)).astimezone(PKT)
    by_trade: dict[str, list[dict]] = defaultdict(list)
    by_blocked: dict[str, list[dict]] = defaultdict(list)
    for trade in trades:
        by_trade[str(trade["symbol"]).upper()].append(trade)
    for event in blocked:
        by_blocked[event["symbol"]].append(event)
    kul_nuqsan = -sum(t["pnl"] for t in trades if t["pnl"] < 0)
    coins = [_coin_stats(symbol, by_trade.get(symbol, []),
                         by_blocked.get(symbol, []),
                         kul_nuqsan, len(blocked))
             for symbol in sorted(set(by_trade) | set(by_blocked))]
    offender = sorted(coins, key=lambda c: (-c["offender_score"],
                                            c["net_pnl"], c["symbol"]))
    nuqsan = sorted((c for c in coins if c["band"]),
                    key=lambda c: (c["net_pnl"], -c["band"], c["symbol"]))
    rukay = sorted(coins, key=lambda c: (-c["rukay_signal"], c["symbol"]))
    return {
        "paper_only": True,
        "warning": "Sirf report hai, coin ban/qaida nahi badalta. "
                   "Sirf farzi paisa.",
        "updated_at_pkt": at.isoformat(),
        "kul": {
            "coin": len(coins),
            "band": len(trades),
            "win": sum(1 for t in trades if t["outcome"] == "win"),
            "lose": sum(1 for t in trades
                        if t["outcome"] in ("lose", "liquidation")),
            "net_pnl": round(sum(t["pnl"] for t in trades), 6),
            "costs": round(sum(t["costs"] for t in trades), 6),
            "rukay_signal_unique": len(blocked),
        },
        "repeat_offender_top10": offender[:10],
        "sab_se_zyada_nuqsan_top10": nuqsan[:10],
        "sab_se_zyada_rukay_top10": rukay[:10],
        "har_coin": offender,
        "saboot_halat": "abhi_ishara_saboot_nahi",
        "saboot_note": (
            f"Coin par dawa/ban tab jab kam az kam {MIN_BAND_EVIDENCE} "
            "band trade hon aur source/ticket size ka farq parkha "
            f"jaye; {MIN_BLOCKED_REPEAT}+ rukay signal sirf repeat "
            "ishara hai. Qaida Chief ke faislay baghair nahi badalna."),
        "data_quality": {
            "blocked": quality or {},
            "band_trade": trade_quality,
        },
    }


def write_snapshot(now: datetime | None = None,
                   root: Path | None = None) -> dict:
    diary = build_list(now=now, root=root)
    target = snapshot_path()
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_name(f".{target.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(diary, ensure_ascii=False, indent=1)
                       + "\n", encoding="utf-8")
        os.replace(tmp, target)
    except OSError:
        pass
    return diary


def report_lines(diary: dict | None = None) -> list[str]:
    diary = diary or build_list()
    kul = diary["kul"]
    lines = [
        "Coin repeat-offender list (sirf report, coin ban/qaida "
        "nahi badalta):",
        f"  kul coin {kul['coin']} band {kul['band']} win {kul['win']} "
        f"lose {kul['lose']} net {kul['net_pnl']:+.4f} "
        f"rukay signal unique {kul['rukay_signal_unique']}",
        "  repeat offender top:",
    ]
    for coin in diary["repeat_offender_top10"][:5]:
        top = (coin["top_wajah"][0]["wajah"]
               if coin["top_wajah"] else "—")
        lines.append(
            f"  {coin['symbol']}: score {coin['offender_score']} "
            f"band {coin['band']} win {coin['win']} lose {coin['lose']} "
            f"net {coin['net_pnl']:+.4f} rukay {coin['rukay_signal']} "
            f"({coin['sample_halat']}/{coin['repeat_ishara']}) "
            f"top wajah: {top}")
    lines.append(f"  {diary['saboot_halat']}: {diary['saboot_note']}")
    return lines
