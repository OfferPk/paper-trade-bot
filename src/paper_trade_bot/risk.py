"""Risk qawaid — design v4 (crypto spot) ke numbers config se aatay hain.

Sakht hadd: leverage nahi, sirf spot long, sirf farzi paisa (USDT).
"""
from __future__ import annotations

import math


def risk_pct_for(closed_trades: int, config: dict) -> float:
    """Is trade par kitna % risk jaiz hai (pehli 30 trades par 0.5%)."""
    risk = config["risk"]
    if closed_trades < int(risk["first_trades_count"]):
        return float(risk["risk_pct_first_trades"])
    return float(risk["risk_pct_max_after_review"])


def risk_amount(capital: float, closed_trades: int, config: dict) -> float:
    return capital * risk_pct_for(closed_trades, config) / 100.0


def position_size(entry: float, stop: float, risk: float,
                  config: dict) -> float:
    """Quantity (fractional, crypto) = risk / (entry - stop).

    Position value ki hadd (config max_position_value, fees mila kar)
    ke andar rakha jata hai. Quantity 8 decimal tak round hoti hai.
    """
    if entry <= 0 or stop <= 0 or stop >= entry:
        raise ValueError("entry/stop durust nahi: stop entry se neechay hona chahiye")
    if risk <= 0:
        raise ValueError("risk raqam sifar ya manfi hai")
    qty = risk / (entry - stop)
    max_value = float(config["risk"]["max_position_value"])
    # Fees + slippage mila kar hadd: asal fill qeemat se thora oopar
    # milti hai (farzi slippage, config se).
    fee_factor = (1.0 + float(config["fees"]["buy_pct"]) / 100.0
                  + float(config["fees"].get("slippage_pct", 0.0)) / 100.0)
    qty = min(qty, max_value / (entry * fee_factor))
    # Floor, round nahi — quantity hadd se oopar kabhi na jaye.
    return math.floor(max(qty, 0.0) * 1e8) / 1e8


def risk_reward(entry: float, stop: float, target: float) -> float:
    if entry <= stop:
        raise ValueError("stop entry se neechay hona chahiye")
    return (target - entry) / (entry - stop)


def check_limits(*, cash: float, capital: float, open_positions: int,
                 position_value: float, new_trades_today: int,
                 weekly_loss: float, config: dict) -> list[str]:
    """Hadd ki khilaf-warzi ki list; khaali list = sab theek."""
    risk = config["risk"]
    problems = []
    if open_positions >= int(risk["max_positions"]):
        problems.append(
            f"positions ki hadd poori hai ({open_positions}/{risk['max_positions']})")
    min_cash = capital * float(risk["min_cash_pct"]) / 100.0
    if cash - position_value < min_cash:
        problems.append(
            f"cash hadd tootegi: kam az kam {risk['min_cash_pct']}% cash bachna chahiye")
    if position_value > float(risk["max_position_value"]):
        problems.append("position value hadd se zyada hai")
    if new_trades_today >= int(risk["max_new_trades_per_day"]):
        problems.append("aaj ki nayi trade ho chuki hai (daily hadd 1)")
    weekly_limit = capital * float(risk["weekly_loss_limit_pct"]) / 100.0
    if weekly_loss >= weekly_limit:
        problems.append("haftay ke nuqsan ki hadd poori ho gayi hai")
    return problems
