"""Paper ledger — JSON file, atomic likhai, sirf farzi paisa (USDT).

Yahan koi exchange login, API key ya asal order ka rasta hai hi nahi.
Har band trade ginti mein aati hai: win / lose / breakeven,
win ratio aur expectancy (USDT/trade aur R mein).
"""
from __future__ import annotations

import json
import os
import tempfile
from datetime import date
from pathlib import Path

from .risk import check_limits, position_size


class LedgerError(ValueError):
    pass


def new_ledger(initial_capital: float, currency: str = "USDT",
               created: str = "") -> dict:
    return {
        "paper_only": True,
        "market": "CRYPTO_SPOT",
        "account": {"currency": currency,
                    "initial_capital": initial_capital,
                    "cash": initial_capital, "created": created},
        "positions": [],
        "closed_trades": [],
        "decision_log": [],
        "lessons": [],
        "history": {},
    }


def load_ledger(path: str | Path) -> dict:
    path = Path(path)
    if not path.exists():
        raise LedgerError(f"ledger file nahi mili: {path}")
    with path.open(encoding="utf-8") as fh:
        data = json.load(fh)
    for key in ("account", "positions", "closed_trades"):
        if key not in data:
            raise LedgerError(f"ledger mein '{key}' nahi hai — file kharab lagti hai")
    data.setdefault("decision_log", [])
    data.setdefault("lessons", [])
    data.setdefault("history", {})
    return data


def save_ledger(path: str | Path, ledger: dict) -> None:
    """Atomic likhai: pehle temp file, phir rename — aadhi file kabhi nahi."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(ledger, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        os.replace(tmp_name, path)
    except BaseException:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def _week_key(day: date) -> tuple[int, int]:
    iso = day.isocalendar()
    return iso[0], iso[1]


def new_trades_on_day(ledger: dict, day: date) -> int:
    """Aaj kitni nayi trades khuli (daily hadd 1 ke liye)."""
    count = 0
    for trade in ledger["closed_trades"]:
        if date.fromisoformat(trade["entry_date"]) == day:
            count += 1
    for pos in ledger["positions"]:
        if date.fromisoformat(pos["entry_date"]) == day:
            count += 1
    return count


def weekly_loss(ledger: dict, day: date) -> float:
    total = 0.0
    for trade in ledger["closed_trades"]:
        if _week_key(date.fromisoformat(trade["exit_date"])) == _week_key(day):
            total += min(trade["pnl"], 0.0)
    return abs(total)


def consecutive_losses(ledger: dict) -> int:
    count = 0
    for trade in reversed(ledger["closed_trades"]):
        if trade["outcome"] == "lose":
            count += 1
        else:
            break
    return count


def losses_on_day(ledger: dict, day: date) -> int:
    return sum(1 for t in ledger["closed_trades"]
               if t["outcome"] == "lose"
               and date.fromisoformat(t["exit_date"]) == day)


def paper_buy(ledger: dict, config: dict, *, symbol: str, entry: float,
              stop: float, target: float, risk_amount: float, reason: str,
              checklist_summary: str, source: str, entry_date: date) -> dict:
    """Farzi spot khareed. Hadd toote to LedgerError — trade nahi hogi."""
    symbol = symbol.upper()
    if any(p["symbol"] == symbol for p in ledger["positions"]):
        raise LedgerError(
            f"{symbol} ki position pehle se khuli hai — averaging down mana hai")
    # Farzi slippage: fill quoted qeemat se thora oopar milti hai
    # (Gemini suggestion — expectancy haqeeqat ke qareeb rahe).
    slippage_pct = float(config["fees"].get("slippage_pct", 0.0))
    fill_entry = entry * (1.0 + slippage_pct / 100.0)
    quantity = position_size(fill_entry, stop, risk_amount, config)
    if quantity <= 0:
        raise LedgerError("position size sifar hai — risk/entry/stop jaancho")
    fee = fill_entry * quantity * float(config["fees"]["buy_pct"]) / 100.0
    cost = fill_entry * quantity + fee
    capital = float(ledger["account"]["initial_capital"])
    problems = check_limits(
        cash=float(ledger["account"]["cash"]), capital=capital,
        open_positions=len(ledger["positions"]),
        position_value=cost,
        new_trades_today=new_trades_on_day(ledger, entry_date),
        weekly_loss=weekly_loss(ledger, entry_date),
        config=config)
    if cost > float(ledger["account"]["cash"]):
        problems.append("cash kam hai")
    if problems:
        raise LedgerError("trade roki gayi: " + "; ".join(problems))
    position = {
        "symbol": symbol, "quantity": quantity, "entry": fill_entry,
        "quoted_entry": entry, "slippage_pct": slippage_pct,
        "stop": stop, "target": target, "risk_amount": risk_amount,
        "entry_fee": round(fee, 6),
        "entry_date": entry_date.isoformat(), "reason": reason,
        "checklist": checklist_summary, "source": source,
    }
    ledger["account"]["cash"] = round(
        float(ledger["account"]["cash"]) - cost, 6)
    ledger["positions"].append(position)
    return position


def post_mortem_template(trade: dict, currency: str = "USDT") -> str:
    return (
        f"Post-mortem {trade['symbol']}: entry {trade['entry']:.4f} "
        f"({trade['entry_date']}), exit {trade['exit']:.4f} ({trade['exit_date']}, "
        f"{trade['exit_reason']}), natija {trade['outcome']} "
        f"{currency} {trade['pnl']:,.2f} ({trade['r_multiple']:.2f}R). "
        "Sawal: qaida toota? achanak market harkat thi? indicator fail hua? "
        "Agli dafa kya mukhtalif hoga? (jawab yahan likho)")


def paper_close(ledger: dict, config: dict, *, symbol: str, exit_price: float,
                exit_date: date, exit_reason: str, source: str = "") -> dict:
    """Farzi farokht — fees ke baad natija ginti mein shamil."""
    symbol = symbol.upper()
    position = next((p for p in ledger["positions"] if p["symbol"] == symbol), None)
    if position is None:
        raise LedgerError(f"{symbol} ki khuli position nahi hai")
    quantity = float(position["quantity"])
    # Farzi slippage exit par bhi: fill quoted qeemat se thora neechay.
    slippage_pct = float(config["fees"].get("slippage_pct", 0.0))
    fill_exit = exit_price * (1.0 - slippage_pct / 100.0)
    fee = fill_exit * quantity * float(config["fees"]["sell_pct"]) / 100.0
    proceeds = fill_exit * quantity - fee
    cost = position["entry"] * quantity + float(position["entry_fee"])
    pnl = proceeds - cost
    outcome = "win" if pnl > 0 else ("lose" if pnl < 0 else "breakeven")
    currency = str(ledger["account"].get("currency", "USDT"))
    trade = {
        **position,
        "exit": fill_exit, "quoted_exit": exit_price,
        "exit_date": exit_date.isoformat(),
        "exit_reason": exit_reason, "exit_fee": round(fee, 6),
        "pnl": round(pnl, 6), "outcome": outcome,
        "r_multiple": round(pnl / float(position["risk_amount"]), 4)
        if position["risk_amount"] else 0.0,
        "exit_source": source,
    }
    trade["post_mortem"] = post_mortem_template(trade, currency)
    ledger["positions"] = [p for p in ledger["positions"] if p["symbol"] != symbol]
    ledger["account"]["cash"] = round(
        float(ledger["account"]["cash"]) + proceeds, 6)
    ledger["closed_trades"].append(trade)
    return trade


def days_held(entry_date: date, today: date) -> int:
    """Crypto 24/7 hai — calendar din ginno, weekend bhi shamil."""
    return max((today - entry_date).days, 0)


def check_exits(ledger: dict, config: dict, market: dict,
                today: date, source: str = "") -> list[dict]:
    """Stop / target / time-stop jaancho.

    market: {symbol: qeemat} ya {symbol: Candle}. Candle ho to daily
    high/low se parkho (24/7 market mein din ke andar stop chhu sakta
    hai). Ek hi candle mein stop aur target dono chhue hon to stop
    pehle gina jata hai — mehfooz andaza, munafa barha kar nahi dikhana.
    MAX-HOLD PEHLE (2026-12-26): time-stop din poora ho gaya ho to
    time-stop unconditional pehle — us din ki high/low horizon ke
    baad ki harkat bhi rakhti hai, target jeet nahi ginna jayega.
    Qeemat hi na mile aur waqt guzar gaya ho to data_gap nishan.
    """
    closed = []
    time_stop = int(config["risk"]["time_stop_days"])
    for position in list(ledger["positions"]):
        symbol = position["symbol"]
        held = days_held(date.fromisoformat(position["entry_date"]), today)
        if symbol not in market:
            if held >= time_stop:
                position["data_gap"] = True
                position["data_gap_reason"] = (
                    "max-hold guzar gaya, qeemat nahi mili")
            continue
        item = market[symbol]
        if hasattr(item, "high") and hasattr(item, "low"):
            high, low, price = float(item.high), float(item.low), float(item.close)
        else:
            high = low = price = float(item)
        if held >= time_stop:
            closed.append(paper_close(
                ledger, config, symbol=symbol, exit_price=price,
                exit_date=today,
                exit_reason=f"time-stop max-hold ({held} din)",
                source=source))
        elif low <= float(position["stop"]):
            closed.append(paper_close(
                ledger, config, symbol=symbol,
                exit_price=float(position["stop"]), exit_date=today,
                exit_reason="stop-loss", source=source))
        elif high >= float(position["target"]):
            closed.append(paper_close(
                ledger, config, symbol=symbol,
                exit_price=float(position["target"]), exit_date=today,
                exit_reason="target", source=source))
    return closed


def stats(ledger: dict) -> dict:
    """Exact ginti: win/lose/breakeven, ratio, ausat, expectancy."""
    closed = ledger["closed_trades"]
    wins = [t for t in closed if t["outcome"] == "win"]
    losses = [t for t in closed if t["outcome"] == "lose"]
    breakeven = [t for t in closed if t["outcome"] == "breakeven"]
    total_pnl = sum(t["pnl"] for t in closed)
    n = len(closed)
    return {
        "currency": str(ledger["account"].get("currency", "USDT")),
        "closed_trades": n,
        "win": len(wins),
        "lose": len(losses),
        "breakeven": len(breakeven),
        "win_ratio_pct": round(len(wins) / n * 100, 2) if n else None,
        "avg_win": round(sum(t["pnl"] for t in wins) / len(wins), 4)
        if wins else None,
        "avg_loss": round(sum(t["pnl"] for t in losses) / len(losses), 4)
        if losses else None,
        "expectancy_per_trade": round(total_pnl / n, 4) if n else None,
        "expectancy_r": round(sum(t["r_multiple"] for t in closed) / n, 4)
        if n else None,
        "total_pnl": round(total_pnl, 4),
        "cash": float(ledger["account"]["cash"]),
        "open_positions": len(ledger["positions"]),
    }
