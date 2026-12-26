"""Backtest: puranay data par wohi 8-point checklist chalao.

Qaida: faisla aaj ke close par, entry aglay din ke open par — aagay ki
qeemat dekh kar faisla nahi hota (lookahead mana hai). Fees shamil hain.
Backtest ka natija asal munafay ki zamanat nahi hai.
"""
from __future__ import annotations

import copy

from .checklist import evaluate
from .data import DataSet
from .ledger import (check_exits, consecutive_losses, new_ledger,
                     paper_buy, stats)


def run_backtest(dataset: DataSet, config: dict) -> dict:
    cfg = copy.deepcopy(config)
    capital = float(cfg["initial_capital"])
    ledger = new_ledger(capital, currency=str(cfg.get("currency", "USDT")), created="backtest")
    min_bars = int(cfg["checklist"]["min_bars"])
    candles = dataset.candles
    decisions = []
    for i in range(min_bars, len(candles) - 1):
        today = candles[i]
        # Pehle khuli position ke exit jaancho (aaj ki high/low se).
        # MAX-HOLD PEHLE (2026-12-26): time-stop din poora ho to
        # aaj ki high/low se stop/target nahi ginna jayega —
        # check_exits time-stop band karega.
        for position in list(ledger["positions"]):
            from datetime import date as _date
            held_days = (today.day - _date.fromisoformat(
                position["entry_date"])).days
            if held_days >= int(cfg["risk"]["time_stop_days"]):
                continue
            if today.low <= float(position["stop"]):
                price, reason = float(position["stop"]), "stop-loss (backtest)"
            elif today.high >= float(position["target"]):
                price, reason = float(position["target"]), "target (backtest)"
            else:
                continue
            from .ledger import paper_close
            paper_close(ledger, cfg, symbol=position["symbol"],
                        exit_price=price, exit_date=today.day,
                        exit_reason=reason, source="backtest")
        check_exits(ledger, cfg, {dataset.symbol: today.close}, today.day,
                    source="backtest")
        if ledger["positions"]:
            continue
        window = DataSet(symbol=dataset.symbol, candles=candles[:i + 1],
                         source=dataset.source)
        result = evaluate(
            window, cfg, capital=capital,
            closed_trades=len(ledger["closed_trades"]),
            consecutive_losses=consecutive_losses(ledger))
        decisions.append({"date": today.day.isoformat(),
                          "passed": result.passed,
                          "failed": result.failed_keys})
        if not result.passed:
            continue
        next_day = candles[i + 1]
        # Entry aglay open par; stop/target ka faasla wohi rakho.
        entry = next_day.open
        stop = entry - (result.entry - result.stop)
        target = entry + (result.target - result.entry)
        try:
            paper_buy(
                ledger, cfg, symbol=dataset.symbol, entry=entry, stop=stop,
                target=target, risk_amount=result.risk_amount,
                reason="backtest: 8-point checklist pass",
                checklist_summary=result.summary(), source="backtest",
                entry_date=next_day.day)
        except ValueError:
            continue
    # Aakhir mein khuli position aakhri close par band karke ginti poori karo.
    if ledger["positions"] and candles:
        from .ledger import paper_close
        last = candles[-1]
        for position in list(ledger["positions"]):
            paper_close(ledger, cfg, symbol=position["symbol"],
                        exit_price=last.close, exit_date=last.day,
                        exit_reason="backtest khatam", source="backtest")
    return {"stats": stats(ledger), "trades": ledger["closed_trades"],
            "decisions": decisions, "ledger": ledger}
