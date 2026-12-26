"""Shadow Rejection Tracker — Gemini suggestion 2026-12-24.

Jo setup 8-point checklist par FAIL ho, woh yahan record hota hai
aur aglay 7 din farzi natija track hota hai: agar trade li jati
to win, loss ya time-stop hota? Is se pata chalay ga kaun si shart
nuqsan se bacha rahi hai aur kaun si achi trades rok rahi hai.

HINDSIGHT BIAS WARNING: yeh data sirf 30 band trades ke baad
review ke liye hai. Do-teen rejected trades oopar chali jayen to
jazbaati ho kar qaida dheela karna mana hai — qawaid pehli 30
band trades tak nahi badlay jayenge. Shadow record asal ya farzi
trade nahi hai, account par is ka koi asar nahi.
"""
from __future__ import annotations

import json
import os
import tempfile
from datetime import date, timedelta
from pathlib import Path

from .checklist import ChecklistResult
from .data import DataSet
from .risk import position_size

WARNING = ("Hindsight bias warning: shadow data sirf 30 band trades ke "
           "baad review ke liye hai, qaida dheela karne ke liye nahi.")


def new_tracker() -> dict:
    return {"paper_only": True, "warning": WARNING, "records": []}


def load_tracker(path: str | Path) -> dict:
    path = Path(path)
    if not path.exists():
        return new_tracker()
    with path.open(encoding="utf-8") as fh:
        data = json.load(fh)
    data.setdefault("records", [])
    data.setdefault("warning", WARNING)
    return data


def save_tracker(path: str | Path, tracker: dict) -> None:
    """Atomic likhai, ledger ki tarah."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(tracker, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        os.replace(tmp_name, path)
    except BaseException:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def record_rejection(tracker: dict, result: ChecklistResult, *,
                     recorded_at: str, source: str,
                     btc_regime: str | None = None) -> dict | None:
    """FAIL setup record karo. Ek symbol ek din mein ek hi record."""
    if result.passed:
        return None
    day = recorded_at[:10]
    for rec in tracker["records"]:
        if rec["symbol"] == result.symbol and rec["recorded_at"][:10] == day:
            return None
    record = {
        "symbol": result.symbol,
        "recorded_at": recorded_at,
        "source": source,
        "price": result.entry,
        "failed_points": result.failed_keys,
        "confirmations": result.confirmations,
        "hypothetical_entry": result.entry,
        "hypothetical_stop": result.stop,
        "hypothetical_target": result.target,
        "risk_reward": round(result.risk_reward, 3),
        "risk_amount": result.risk_amount,
        "currency": result.currency,
        "support_low": result.support_low,
        "support_high": result.support_high,
        "distance_above_support_pct": (
            round(result.distance_above_support_pct, 2)
            if result.distance_above_support_pct is not None else None),
        "distance_in_atr": (round(result.distance_in_atr, 3)
                            if result.distance_in_atr is not None else None),
        "btc_regime": btc_regime,
        "status": "tracking",
        "outcome": None,
    }
    tracker["records"].append(record)
    return record


def _hypothetical_pnl(record: dict, exit_price: float, config: dict) -> float:
    """Farzi natija fees + slippage ke saath (account par asar nahi)."""
    entry = float(record["hypothetical_entry"])
    stop = float(record["hypothetical_stop"])
    slippage = float(config["fees"].get("slippage_pct", 0.0)) / 100.0
    fill_entry = entry * (1.0 + slippage)
    fill_exit = exit_price * (1.0 - slippage)
    qty = position_size(fill_entry, stop, float(record["risk_amount"]), config)
    buy_fee = fill_entry * qty * float(config["fees"]["buy_pct"]) / 100.0
    sell_fee = fill_exit * qty * float(config["fees"]["sell_pct"]) / 100.0
    return round((fill_exit - fill_entry) * qty - buy_fee - sell_fee, 4)


def update_outcomes(tracker: dict, datasets: dict[str, DataSet],
                    config: dict, *, today: date | None = None) -> list[dict]:
    """Tracking records ka 7-din farzi natija taaza karo.

    Record walay din ke baad ki candles dekhi jati hain. Ek hi
    candle mein stop aur target dono chhue hon to stop pehle —
    mehfooz andaza. 7 din poora honay par time-stop close.
    """
    track_days = int(config.get("diagnostics", {}).get("shadow_track_days", 7))
    updated = []
    for record in tracker["records"]:
        if record.get("status") != "tracking":
            continue
        start = date.fromisoformat(record["recorded_at"][:10])
        deadline = start + timedelta(days=track_days)
        dataset = datasets.get(record["symbol"])
        if dataset is None:
            if today is not None and today >= deadline:
                record["data_gap"] = True
                record["data_gap_reason"] = (
                    "max-hold guzar gaya, candle data nahi mila")
            continue
        stop = float(record["hypothetical_stop"])
        target = float(record["hypothetical_target"])
        outcome = None
        for candle in dataset.candles:
            if candle.day <= start or candle.day > deadline:
                continue
            if candle.low <= stop:
                outcome = ("would_lose", stop, candle.day, "stop-loss")
                break
            if candle.high >= target:
                outcome = ("would_win", target, candle.day, "target")
                break
        if outcome is None:
            last_day = today or (dataset.last.day if dataset.last else start)
            if last_day >= deadline:
                close = next((c.close for c in reversed(dataset.candles)
                              if c.day <= deadline), None)
                if close is None:
                    record["data_gap"] = True
                    record["data_gap_reason"] = (
                        "max-hold guzar gaya, in-horizon candle nahi")
                if close is not None:
                    pnl = _hypothetical_pnl(record, close, config)
                    kind = ("would_win" if pnl > 0 else
                            "would_lose" if pnl < 0 else "would_breakeven")
                    outcome = (kind, close, deadline, "time-stop (7 din)")
        if outcome is not None:
            kind, exit_price, exit_day, reason = outcome
            pnl = _hypothetical_pnl(record, exit_price, config)
            record["status"] = "resolved"
            record["outcome"] = {
                "result": kind,
                "exit_price": exit_price,
                "exit_date": exit_day.isoformat(),
                "exit_reason": reason,
                "hypothetical_pnl": pnl,
                "hypothetical_r": round(
                    pnl / float(record["risk_amount"]), 3)
                if record["risk_amount"] else None,
                "note": "farzi natija hai, account par asar nahi; " + WARNING,
            }
            updated.append(record)
    return updated


def shadow_stats(tracker: dict) -> dict:
    records = tracker.get("records", [])
    resolved = [r for r in records if r.get("status") == "resolved"]
    return {
        "total": len(records),
        "tracking": len(records) - len(resolved),
        "resolved": len(resolved),
        "would_win": sum(1 for r in resolved
                         if r["outcome"]["result"] == "would_win"),
        "would_lose": sum(1 for r in resolved
                          if r["outcome"]["result"] == "would_lose"),
        "would_breakeven": sum(1 for r in resolved
                               if r["outcome"]["result"] == "would_breakeven"),
    }
