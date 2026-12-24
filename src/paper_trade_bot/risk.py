"""Risk qawaid — design v3 ke numbers config se aatay hain, code mein hardcode nahi."""
from __future__ import annotations


def risk_pct_for(closed_trades: int, config: dict,
                 before_holiday: bool = False) -> float:
    """Is trade par kitna % risk jaiz hai."""
    risk = config["risk"]
    if before_holiday:
        return float(risk["risk_pct_before_holiday"])
    if closed_trades < int(risk["first_trades_count"]):
        return float(risk["risk_pct_first_trades"])
    return float(risk["risk_pct_max_after_review"])


def risk_amount_pkr(capital_pkr: float, closed_trades: int, config: dict,
                    before_holiday: bool = False) -> float:
    return capital_pkr * risk_pct_for(closed_trades, config, before_holiday) / 100.0


def position_size(entry: float, stop: float, risk_pkr: float,
                  config: dict) -> int:
    """Shares = risk / (entry - stop), position value ki hadd ke andar."""
    if entry <= 0 or stop <= 0 or stop >= entry:
        raise ValueError("entry/stop durust nahi: stop entry se neechay hona chahiye")
    if risk_pkr <= 0:
        raise ValueError("risk raqam sifar ya manfi hai")
    shares = int(risk_pkr // (entry - stop))
    max_value = float(config["risk"]["max_position_value_pkr"])
    fee_factor = 1.0 + float(config["fees"]["buy_pct"]) / 100.0
    shares = min(shares, int(max_value // (entry * fee_factor)))
    return max(shares, 0)


def risk_reward(entry: float, stop: float, target: float) -> float:
    if entry <= stop:
        raise ValueError("stop entry se neechay hona chahiye")
    return (target - entry) / (entry - stop)


def check_limits(*, cash_pkr: float, capital_pkr: float, open_positions: int,
                 position_value_pkr: float, new_trades_this_week: int,
                 weekly_loss_pkr: float, config: dict) -> list[str]:
    """Hadd ki khilaf-warzi ki list; khaali list = sab theek."""
    risk = config["risk"]
    problems = []
    if open_positions >= int(risk["max_positions"]):
        problems.append(
            f"positions ki hadd poori hai ({open_positions}/{risk['max_positions']})")
    min_cash = capital_pkr * float(risk["min_cash_pct"]) / 100.0
    if cash_pkr - position_value_pkr < min_cash:
        problems.append(
            f"cash hadd tootegi: kam az kam {risk['min_cash_pct']}% cash bachna chahiye")
    if position_value_pkr > float(risk["max_position_value_pkr"]):
        problems.append("position value hadd se zyada hai")
    if new_trades_this_week >= int(risk["max_new_trades_per_week"]):
        problems.append("is haftay ki nayi trade ho chuki hai")
    weekly_limit = capital_pkr * float(risk["weekly_loss_limit_pct"]) / 100.0
    if weekly_loss_pkr >= weekly_limit:
        problems.append("haftay ke nuqsan ki hadd poori ho gayi hai")
    return problems
