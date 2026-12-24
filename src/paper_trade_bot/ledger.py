"""Paper ledger — JSON file, atomic likhai, sirf farzi paisa.

Yahan koi broker, account ya asal order ka rasta hai hi nahi.
Har band trade ginti mein aati hai: win / lose / breakeven,
win ratio aur expectancy (PKR/trade aur R mein).
"""
from __future__ import annotations

import json
import os
import tempfile
from datetime import date, timedelta
from pathlib import Path

from .risk import check_limits, position_size


class LedgerError(ValueError):
    pass


def new_ledger(initial_capital_pkr: float, created: str = "") -> dict:
    return {
        "paper_only": True,
        "account": {"initial_capital_pkr": initial_capital_pkr,
                    "cash_pkr": initial_capital_pkr, "created": created},
        "positions": [],
        "closed_trades": [],
        "decision_log": [],
        "lessons": [],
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


def new_trades_in_week(ledger: dict, day: date) -> int:
    count = 0
    for trade in ledger["closed_trades"]:
        if _week_key(date.fromisoformat(trade["entry_date"])) == _week_key(day):
            count += 1
    for pos in ledger["positions"]:
        if _week_key(date.fromisoformat(pos["entry_date"])) == _week_key(day):
            count += 1
    return count


def weekly_loss_pkr(ledger: dict, day: date) -> float:
    total = 0.0
    for trade in ledger["closed_trades"]:
        if _week_key(date.fromisoformat(trade["exit_date"])) == _week_key(day):
            total += min(trade["pnl_pkr"], 0.0)
    return abs(total)


def consecutive_losses(ledger: dict) -> int:
    count = 0
    for trade in reversed(ledger["closed_trades"]):
        if trade["outcome"] == "lose":
            count += 1
        else:
            break
    return count


def paper_buy(ledger: dict, config: dict, *, symbol: str, entry: float,
              stop: float, target: float, risk_pkr: float, reason: str,
              checklist_summary: str, source: str, entry_date: date) -> dict:
    """Farzi khareed. Hadd toote to LedgerError — trade nahi hogi."""
    symbol = symbol.upper()
    if any(p["symbol"] == symbol for p in ledger["positions"]):
        raise LedgerError(
            f"{symbol} ki position pehle se khuli hai — averaging down mana hai")
    shares = position_size(entry, stop, risk_pkr, config)
    if shares <= 0:
        raise LedgerError("position size sifar hai — risk/entry/stop jaancho")
    fee = entry * shares * float(config["fees"]["buy_pct"]) / 100.0
    cost = entry * shares + fee
    capital = float(ledger["account"]["initial_capital_pkr"])
    problems = check_limits(
        cash_pkr=float(ledger["account"]["cash_pkr"]), capital_pkr=capital,
        open_positions=len(ledger["positions"]),
        position_value_pkr=cost,
        new_trades_this_week=new_trades_in_week(ledger, entry_date),
        weekly_loss_pkr=weekly_loss_pkr(ledger, entry_date),
        config=config)
    if cost > float(ledger["account"]["cash_pkr"]):
        problems.append("cash kam hai")
    if problems:
        raise LedgerError("trade roki gayi: " + "; ".join(problems))
    position = {
        "symbol": symbol, "shares": shares, "entry": entry, "stop": stop,
        "target": target, "risk_pkr": risk_pkr, "entry_fee_pkr": round(fee, 2),
        "entry_date": entry_date.isoformat(), "reason": reason,
        "checklist": checklist_summary, "source": source,
    }
    ledger["account"]["cash_pkr"] = round(
        float(ledger["account"]["cash_pkr"]) - cost, 2)
    ledger["positions"].append(position)
    return position


def post_mortem_template(trade: dict) -> str:
    return (
        f"Post-mortem {trade['symbol']}: entry {trade['entry']:.2f} "
        f"({trade['entry_date']}), exit {trade['exit']:.2f} ({trade['exit_date']}, "
        f"{trade['exit_reason']}), natija {trade['outcome']} "
        f"PKR {trade['pnl_pkr']:,.2f} ({trade['r_multiple']:.2f}R). "
        "Sawal: qaida toota? achanak market harkat thi? indicator fail hua? "
        "Agli dafa kya mukhtalif hoga? (jawab yahan likho)")


def paper_close(ledger: dict, config: dict, *, symbol: str, exit_price: float,
                exit_date: date, exit_reason: str, source: str = "") -> dict:
    """Farzi farokht — fees ke baad natija ginti mein shamil."""
    symbol = symbol.upper()
    position = next((p for p in ledger["positions"] if p["symbol"] == symbol), None)
    if position is None:
        raise LedgerError(f"{symbol} ki khuli position nahi hai")
    shares = int(position["shares"])
    fee = exit_price * shares * float(config["fees"]["sell_pct"]) / 100.0
    proceeds = exit_price * shares - fee
    cost = position["entry"] * shares + float(position["entry_fee_pkr"])
    pnl = proceeds - cost
    outcome = "win" if pnl > 0 else ("lose" if pnl < 0 else "breakeven")
    trade = {
        **position,
        "exit": exit_price, "exit_date": exit_date.isoformat(),
        "exit_reason": exit_reason, "exit_fee_pkr": round(fee, 2),
        "pnl_pkr": round(pnl, 2), "outcome": outcome,
        "r_multiple": round(pnl / float(position["risk_pkr"]), 4)
        if position["risk_pkr"] else 0.0,
        "exit_source": source,
    }
    trade["post_mortem"] = post_mortem_template(trade)
    ledger["positions"] = [p for p in ledger["positions"] if p["symbol"] != symbol]
    ledger["account"]["cash_pkr"] = round(
        float(ledger["account"]["cash_pkr"]) + proceeds, 2)
    ledger["closed_trades"].append(trade)
    return trade


def trading_days_held(entry_date: date, today: date) -> int:
    """Haftay ke kaam walay din ginno (chhutti ka calendar bahir se tay hota hai)."""
    if today <= entry_date:
        return 0
    days = 0
    cursor = entry_date
    while cursor < today:
        cursor += timedelta(days=1)
        if cursor.weekday() < 5:
            days += 1
    return days


def check_exits(ledger: dict, config: dict, prices: dict[str, float],
                today: date, source: str = "") -> list[dict]:
    """Stop / target / time-stop poora ho to position band karo."""
    closed = []
    time_stop = int(config["risk"]["time_stop_trading_days"])
    for position in list(ledger["positions"]):
        symbol = position["symbol"]
        if symbol not in prices:
            continue
        price = float(prices[symbol])
        held = trading_days_held(date.fromisoformat(position["entry_date"]), today)
        if price <= float(position["stop"]):
            closed.append(paper_close(
                ledger, config, symbol=symbol,
                exit_price=float(position["stop"]), exit_date=today,
                exit_reason="stop-loss", source=source))
        elif price >= float(position["target"]):
            closed.append(paper_close(
                ledger, config, symbol=symbol,
                exit_price=float(position["target"]), exit_date=today,
                exit_reason="target", source=source))
        elif held >= time_stop:
            closed.append(paper_close(
                ledger, config, symbol=symbol, exit_price=price,
                exit_date=today, exit_reason=f"time-stop ({held} trading din)",
                source=source))
    return closed


def stats(ledger: dict) -> dict:
    """Exact ginti: win/lose/breakeven, ratio, ausat, expectancy."""
    closed = ledger["closed_trades"]
    wins = [t for t in closed if t["outcome"] == "win"]
    losses = [t for t in closed if t["outcome"] == "lose"]
    breakeven = [t for t in closed if t["outcome"] == "breakeven"]
    total_pnl = sum(t["pnl_pkr"] for t in closed)
    n = len(closed)
    return {
        "closed_trades": n,
        "win": len(wins),
        "lose": len(losses),
        "breakeven": len(breakeven),
        "win_ratio_pct": round(len(wins) / n * 100, 2) if n else None,
        "avg_win_pkr": round(sum(t["pnl_pkr"] for t in wins) / len(wins), 2)
        if wins else None,
        "avg_loss_pkr": round(sum(t["pnl_pkr"] for t in losses) / len(losses), 2)
        if losses else None,
        "expectancy_pkr_per_trade": round(total_pnl / n, 2) if n else None,
        "expectancy_r": round(sum(t["r_multiple"] for t in closed) / n, 4)
        if n else None,
        "total_pnl_pkr": round(total_pnl, 2),
        "cash_pkr": float(ledger["account"]["cash_pkr"]),
        "open_positions": len(ledger["positions"]),
    }
