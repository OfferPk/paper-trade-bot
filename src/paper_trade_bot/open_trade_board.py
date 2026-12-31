"""Open-trade umar aur faasla board — sirf report, qaida nahi.

Chief hukm 2027-01-01 01:15 PKT (01:01 hourly idea): khuli farzi
trade kitni dair se hai aur stop/target se kitni door, ek satar
mein dikhao.

Core: tamam asal paper/shadow ledgers ki khuli trades, har ek ki
umar (entry se ab tak), live qeemat, stop/target se faasla % aur
R mein, ek satar report. Daily-target aur $1000 portfolio mirror
records kul ginti mein dobara nahi ginay jatay.

Enhancements:
1. Max-hold deadline, bacha waqt aur hold ka guzra hissa %.
2. Khatra label: stop_qareeb / target_qareeb / darmiyan /
   stop_paar / target_paar (exit jaanch pending ishara, sirf
   report — exit yahan kabhi nahi hota).
3. Unrealized R aur farzi gross pnl (margin x leverage hisaab,
   fees alag note; net ka dawa nahi).
4. Source/direction/timeframe breakdown, sab se purani aur stop
   ke sab se qareeb trade.
5. Live qeemat na mile to data_gap label, purani qeemat ka
   andaza kabhi nahi; mirror/kharab ginti, atomic dashboard
   snapshot; fail ho to scan kabhi nahi rukta.

Koi gate, volume, 120-second hadd, entry, exit, sizing ya risk
qaida nahi badalta. Sirf farzi paisa; asal paisa/login/order ka
koi rasta yahan nahi. Live qeemat public ticker, bina key/login.
"""
from __future__ import annotations

import json
import os
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

PKT = timezone(timedelta(hours=5))
REPO_ROOT = Path(__file__).resolve().parents[2]
STOP_QAREEB_R = 0.25
TARGET_QAREEB_R = 0.25


def snapshot_path() -> Path:
    override = os.environ.get("PAPER_OPEN_TRADE_SNAPSHOT")
    if override:
        return Path(override)
    return REPO_ROOT / "docs" / "library" / "open-trade-board.json"


def _parse(value):
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, (int, float)):
        seconds = float(value) / 1000.0 if float(value) > 1e11 else float(value)
        try:
            parsed = datetime.fromtimestamp(seconds, tz=timezone.utc)
        except (OverflowError, OSError, ValueError):
            return None
    elif value:
        try:
            parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        except ValueError:
            return None
    else:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=PKT)
    return parsed.astimezone(PKT)


def _number(value, default=None):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _direction(trade: dict) -> str:
    direction = trade.get("direction")
    if not direction and isinstance(trade.get("signal"), dict):
        direction = trade["signal"].get("direction")
    direction = str(direction or "long").lower()
    return direction if direction in ("long", "short") else "long"


def normalize_open(trade, source: str, timeframe=None) -> dict | None:
    """Ledger khuli trade ko board record banao; asal khana na ho to None."""
    if not isinstance(trade, dict):
        return None
    entry = _number(trade.get("entry") or trade.get("entry_price"))
    stop = _number(trade.get("stop") or trade.get("stop_loss"))
    target = _number(trade.get("target") or trade.get("take_profit"))
    opened = _parse(trade.get("opened_at_pkt") or trade.get("opened_at")
                    or trade.get("entry_at") or trade.get("entry_price_at_pkt"))
    symbol = str(trade.get("symbol") or "").strip()
    if not symbol or entry is None or entry <= 0 or opened is None:
        return None
    tf = trade.get("timeframe_minutes", timeframe)
    if tf is None and isinstance(trade.get("signal"), dict):
        tf = trade["signal"].get("timeframe_minutes")
    hold_hours = _number(trade.get("hold_hours")
                         or trade.get("max_hold_hours"))
    deadline = _parse(trade.get("max_hold_deadline_pkt")
                      or trade.get("deadline_pkt")
                      or trade.get("time_stop_at"))
    if deadline is None and hold_hours:
        deadline = opened + timedelta(hours=hold_hours)
    return {
        "source": source,
        "symbol": symbol,
        "direction": _direction(trade),
        "timeframe_minutes": tf,
        "skill": trade.get("skill") or trade.get("strategy"),
        "entry": entry,
        "stop": stop,
        "target": target,
        "margin": _number(trade.get("margin") or trade.get("risk_amount")),
        "leverage": _number(trade.get("leverage"), 1.0) or 1.0,
        "opened_at_pkt": opened.isoformat(),
        "hold_hours": hold_hours,
        "max_hold_deadline_pkt": deadline.isoformat() if deadline else None,
        "paper_only": True,
    }


def collect_open(root: Path | None = None) -> tuple[list[dict], dict]:
    """Asal ledgers se khuli trades; mirror duplicate kul mein nahi."""
    base = Path(root) if root else REPO_ROOT
    data = base / "data"
    rows: list[dict] = []
    quality = {"kharab_record": 0, "mirror_duplicate_chhoray": 0,
               "source_files": {}}

    def add(trade, source, timeframe=None):
        if not trade:
            quality["source_files"].setdefault(source, 0)
            return
        row = normalize_open(trade, source, timeframe)
        if row is None:
            quality["kharab_record"] += 1
        else:
            rows.append(row)
            quality["source_files"][source] = \
                quality["source_files"].get(source, 0) + 1

    add(_read_json(data / "challenge_10_to_100.json").get("open_trade"),
        "challenge_10_to_100", 60)
    leverage = _read_json(data / "leverage_experiment.json")
    for sleeve, ledger in (leverage.get("sleeves") or {}).items():
        if isinstance(ledger, dict):
            add(ledger.get("open_trade"), f"leverage_{sleeve}", 5)
    add(_read_json(data / "wallet_20.json").get("open_trade"), "wallet_20", 5)
    cohorts = _read_json(data / "cohorts.json")
    for label, ledger in (cohorts.get("cohorts") or {}).items():
        if isinstance(ledger, dict):
            minutes = {"15m": 15, "30m": 30, "60m": 60}.get(label)
            add(ledger.get("open_trade"), f"cohort_{label}", minutes)
    add(_read_json(data / "danger_skills.json").get("open_trade"),
        "danger_skills")
    add(_read_json(data / "sympathy.json").get("open_trade"), "sympathy")
    live = _read_json(data / "ledger.json")
    for position in live.get("positions") or []:
        add(position, "live_spot")
    add(_read_json(data / "paper_1000_to_10000.json").get("open_trade"),
        "paper_1000_to_10000")

    daily = _read_json(data / "daily_target.json")
    for day in (daily.get("days") or {}).values():
        if isinstance(day, dict) and day.get("open_trade"):
            quality["mirror_duplicate_chhoray"] += 1
    portfolio = _read_json(base / "docs" / "library" / "portfolio.json")
    if portfolio.get("open_trade"):
        quality["mirror_duplicate_chhoray"] += 1

    rows.sort(key=lambda row: row["opened_at_pkt"])
    return rows, quality


def _default_fetcher(root: Path):
    config = _read_json(root / "config.json")
    config.setdefault("data", {})["timeout_seconds"] = min(
        int(config.get("data", {}).get("timeout_seconds", 8) or 8), 8)

    def fetch(symbol):
        from .data import fetch_live_price
        return fetch_live_price(symbol, config)
    return fetch


def _enrich(row: dict, now: datetime, live: dict | None,
            live_error: str | None) -> dict:
    item = dict(row)
    opened = _parse(row["opened_at_pkt"])
    age_minutes = max(0.0, (now - opened).total_seconds() / 60)
    item["umar_minutes"] = round(age_minutes, 1)
    item["umar_ghantay"] = round(age_minutes / 60, 2)
    deadline = _parse(row.get("max_hold_deadline_pkt"))
    if deadline is not None:
        item["bacha_minutes"] = round(
            (deadline - now).total_seconds() / 60, 1)
        kul_hold = (deadline - opened).total_seconds() / 60
        item["hold_guzra_pct"] = (round(age_minutes / kul_hold * 100, 1)
                                  if kul_hold > 0 else None)
    else:
        item["bacha_minutes"] = None
        item["hold_guzra_pct"] = None

    entry, stop, target = row["entry"], row.get("stop"), row.get("target")
    sign = 1.0 if row["direction"] == "long" else -1.0
    risk_dist = abs(entry - stop) if stop else None
    item["risk_faasla_pct"] = (round(risk_dist / entry * 100, 4)
                               if risk_dist else None)
    if live is None:
        item.update({
            "live_price": None, "live_source": None, "live_at_pkt": None,
            "live_halat": "data_gap", "live_error": live_error,
            "harkat_pct": None, "unrealized_r": None,
            "unrealized_gross_pnl_farzi": None,
            "stop_se_faasla_pct": None, "stop_se_faasla_r": None,
            "target_se_faasla_pct": None, "target_se_faasla_r": None,
            "target_taraf_progress_pct": None, "khatra_label": "data_gap",
        })
        return item

    price = float(live["price"])
    move_pct = sign * (price - entry) / entry * 100
    unrealized_r = (sign * (price - entry) / risk_dist
                    if risk_dist else None)
    stop_r = (sign * (price - stop) / risk_dist
              if stop and risk_dist else None)
    target_r = (sign * (target - price) / risk_dist
                if target and risk_dist else None)
    progress = None
    if target and abs(target - entry) > 0:
        progress = round(sign * (price - entry)
                         / abs(target - entry) * 100, 1)
    if stop_r is not None and stop_r <= 0:
        label = "stop_paar_exit_jaanch_pending"
    elif target_r is not None and target_r <= 0:
        label = "target_paar_exit_jaanch_pending"
    elif stop_r is not None and stop_r < STOP_QAREEB_R:
        label = "stop_qareeb"
    elif target_r is not None and target_r < TARGET_QAREEB_R:
        label = "target_qareeb"
    else:
        label = "darmiyan"
    margin = row.get("margin")
    gross = (round(margin * row["leverage"] * move_pct / 100, 6)
             if margin else None)
    item.update({
        "live_price": price,
        "live_source": live.get("source"),
        "live_at_pkt": live.get("fetched_at_pkt"),
        "live_halat": "live",
        "live_error": None,
        "harkat_pct": round(move_pct, 4),
        "unrealized_r": (round(unrealized_r, 4)
                         if unrealized_r is not None else None),
        "unrealized_gross_pnl_farzi": gross,
        "stop_se_faasla_pct": (round(sign * (price - stop) / price * 100, 4)
                               if stop else None),
        "stop_se_faasla_r": round(stop_r, 4) if stop_r is not None else None,
        "target_se_faasla_pct": (
            round(sign * (target - price) / price * 100, 4)
            if target else None),
        "target_se_faasla_r": (round(target_r, 4)
                               if target_r is not None else None),
        "target_taraf_progress_pct": progress,
        "khatra_label": label,
    })
    return item


def build_board(rows: list[dict] | None = None,
                quality: dict | None = None,
                now: datetime | None = None,
                root: Path | None = None,
                fetcher=None) -> dict:
    base = Path(root) if root else REPO_ROOT
    if rows is None:
        rows, collected = collect_open(base)
        quality = quality or collected
    at = (now or datetime.now(PKT)).astimezone(PKT)
    fetch = fetcher or _default_fetcher(base)
    cache: dict[str, tuple[dict | None, str | None]] = {}
    enriched = []
    for row in rows:
        symbol = row["symbol"]
        if symbol not in cache:
            try:
                cache[symbol] = (fetch(symbol), None)
            except Exception as exc:  # report hai, scan kabhi nahi rukta
                cache[symbol] = (None, str(exc)[:300])
        live, error = cache[symbol]
        enriched.append(_enrich(row, at, live, error))
    live_rows = [r for r in enriched if r["live_halat"] == "live"]
    stop_qareeb = min(
        (r for r in live_rows if r["stop_se_faasla_r"] is not None),
        key=lambda r: r["stop_se_faasla_r"], default=None)
    return {
        "paper_only": True,
        "warning": "Sirf report hai, entry/exit/trade qaida nahi badalta. "
                   "Sirf farzi paisa. Unrealized gross hai, fees band "
                   "honay par lagegi, net ka dawa nahi.",
        "updated_at_pkt": at.isoformat(),
        "kul_khuli": len(enriched),
        "live_qeemat_wali": len(live_rows),
        "data_gap_wali": len(enriched) - len(live_rows),
        "source_wise": dict(Counter(r["source"] for r in enriched)
                            .most_common()),
        "direction_wise": dict(Counter(r["direction"] for r in enriched)
                               .most_common()),
        "timeframe_wise": dict(Counter(
            str(r["timeframe_minutes"]) for r in enriched).most_common()),
        "khatra_label_wise": dict(Counter(r["khatra_label"]
                                          for r in enriched).most_common()),
        "sab_se_purani": enriched[0] if enriched else None,
        "stop_ke_sab_se_qareeb": stop_qareeb,
        "kul_unrealized_gross_pnl_farzi": round(sum(
            r["unrealized_gross_pnl_farzi"] or 0 for r in live_rows), 6),
        "khuli_trades": enriched,
        "data_quality": quality or {
            "kharab_record": 0, "mirror_duplicate_chhoray": 0,
            "source_files": {}},
    }


def write_snapshot(now: datetime | None = None,
                   root: Path | None = None, fetcher=None) -> dict:
    board = build_board(now=now, root=root, fetcher=fetcher)
    target = snapshot_path()
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_name(f".{target.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(board, ensure_ascii=False, indent=1)
                       + "\n", encoding="utf-8")
        os.replace(tmp, target)
    except OSError:
        pass
    return board


def _fmt(value, suffix=""):
    return "—" if value is None else f"{value}{suffix}"


def trade_line(row: dict) -> str:
    """Ek satar: umar + live + stop/target faasla."""
    umar = (f"{row['umar_ghantay']} ghantay"
            if row["umar_ghantay"] >= 1 else f"{row['umar_minutes']} minute")
    bacha = (f", max-hold mein {_fmt(row['bacha_minutes'])} minute bacha"
             if row.get("bacha_minutes") is not None else "")
    if row["live_halat"] != "live":
        return (f"{row['symbol']} {row['direction']} "
                f"{_fmt(row['timeframe_minutes'])}m ({row['source']}) "
                f"umar {umar}{bacha}, entry {row['entry']}, "
                f"live qeemat data_gap (andaza nahi), "
                f"stop {_fmt(row.get('stop'))} target "
                f"{_fmt(row.get('target'))}")
    gross = row["unrealized_gross_pnl_farzi"]
    return (f"{row['symbol']} {row['direction']} "
            f"{_fmt(row['timeframe_minutes'])}m ({row['source']}) "
            f"umar {umar}{bacha}, entry {row['entry']} live "
            f"{row['live_price']} harkat {row['harkat_pct']:+.4f}% "
            f"unrealized {_fmt(row['unrealized_r'])}R gross farzi "
            f"{'—' if gross is None else format(gross, '+.4f')}, "
            f"stop se {_fmt(row['stop_se_faasla_pct'])}% "
            f"({_fmt(row['stop_se_faasla_r'])}R) door, target se "
            f"{_fmt(row['target_se_faasla_pct'])}% "
            f"({_fmt(row['target_se_faasla_r'])}R) door, "
            f"progress {_fmt(row['target_taraf_progress_pct'])}%, "
            f"{row['khatra_label']}")


def report_lines(board: dict | None = None) -> list[str]:
    board = board or build_board()
    lines = [
        "Open-trade umar/faasla board (sirf report, qaida nahi badalta):",
        f"  kul khuli {board['kul_khuli']} live qeemat wali "
        f"{board['live_qeemat_wali']} data_gap {board['data_gap_wali']} "
        f"kul unrealized gross farzi "
        f"{board['kul_unrealized_gross_pnl_farzi']:+.4f} "
        f"(fees band honay par, net dawa nahi)",
    ]
    if not board["khuli_trades"]:
        lines.append("  khuli trade koi nahi")
    lines.extend(f"  {trade_line(row)}" for row in board["khuli_trades"])
    quality = board["data_quality"]
    lines.append(
        f"  mirror duplicate chhoray {quality['mirror_duplicate_chhoray']} "
        f"kharab record {quality['kharab_record']}")
    return lines
