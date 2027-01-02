"""20 dollar ticket wallet — nayi short/long strategy ka alag shadow.

Chief hukm 2026-12-26 02:36 PKT: is baar trade 20 dollar se
start karo, har trade mein 20 dollar lagao, end par wallet check
karo kya profit hota hai.

Tartib: wallet shuru 200 USDT farzi taake 10 ticket (har trade
margin 20 USDT) ghoom sakein — ek haar se wallet band nahi hota
aur ginti ka saboot banta hai. Har trade fixed 20 margin hai,
haar ke baad ticket nahi barhta (martingale mana). Leverage 50x
rakha hai: 100x par costs margin ka takreeban 14% kha jatay hain
aur liquidation sirf 0.5% ulta move par hai, 50x par costs
takreeban 7% aur liquidation 1.5% par — refined strategy ki
parakh ke liye 50x saaf saboot dega. Purani 50x/100x sleeves aur
challenge/live bilkul alag barqarar hain, mix nahi.

Sakht hadd: sirf farzi paisa, asal order/login/API key kabhi
nahi. Fees/funding/slippage/liquidation ka wohi hisaab jo
leverage experiment mein hai. Rozana nuqsan hadd 40 USDT (2
ticket), rozana zyada se zyada 10 trades, balance 20 se kam ho
to wallet halt — ticket aadha nahi hoga.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .data import Candle
from .leverage import lcfg, leverage_plan, trade_costs

PKT = timezone(timedelta(hours=5))


def wcfg(config: dict) -> dict:
    cfg = config.get("wallet_20", {})
    if not cfg.get("shadow_only", True) or cfg.get("real_orders"):
        raise ValueError("wallet_20 shadow_only nahi — bot ruk gaya")
    return cfg


def new_wallet(config: dict, created: str = "") -> dict:
    cfg = wcfg(config)
    initial = float(cfg.get("initial_capital", 200.0))
    return {
        "paper_only": True, "shadow_only": True,
        "warning": ("20 dollar ticket SHADOW wallet hai: sirf farzi "
                    "paisa, asal order/login kabhi nahi. Har trade "
                    "margin 20 USDT fixed, martingale mana."),
        "created": created or datetime.now(PKT).isoformat(),
        "initial_capital": initial, "balance": initial,
        "ticket_margin": float(cfg.get("ticket_margin", 20.0)),
        "leverage": int(cfg.get("leverage", 50)),
        "open_trade": None, "closed_trades": [],
        "total_try": 0, "halted": False, "halt_reason": None,
        "signal_log": []}


def load_wallet(path: str | Path, config: dict) -> dict:
    path = Path(path)
    if not path.exists():
        return new_wallet(config)
    with path.open(encoding="utf-8") as fh:
        data = json.load(fh)
    if not data.get("shadow_only"):
        raise ValueError("wallet ledger shadow_only nahi — ruk gaya")
    return data


def save_wallet(path: str | Path, data: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n",
                   encoding="utf-8")
    tmp.replace(path)


def _day_loss(wallet: dict, day: str) -> float:
    return -sum(float(t["pnl"]) for t in wallet["closed_trades"]
                if str(t.get("exit_at", ""))[:10] == day
                and float(t["pnl"]) < 0)


def _trades_on_day(wallet: dict, day: str) -> int:
    return sum(1 for t in wallet["closed_trades"]
               if str(t.get("exit_at", ""))[:10] == day)


def wallet_plan(signal: dict, wallet: dict, config: dict) -> dict:
    """Fixed 20 ticket ka plan: leverage_plan ke gates, margin fixed.

    leverage_plan margin balance ke % se nikalta hai; yahan balance
    aisi farzi di jati hai ke margin ticket ke barabar aaye, phir
    margin/notional/costs ticket par dobara tay hotay hain.
    """
    cfg = wcfg(config)
    ticket = float(cfg.get("ticket_margin", 20.0))
    leverage = float(cfg.get("leverage", 50))
    margin_pct = float(lcfg(config).get("margin_pct_of_balance", 10.0))
    plan = leverage_plan(signal, ticket * 100.0 / margin_pct,
                         leverage, config)
    plan["margin"] = round(ticket, 6)
    plan["notional"] = round(ticket * leverage, 6)
    plan["costs"] = trade_costs(plan["notional"], ticket, config,
                                holding_minutes=float(
                                    lcfg(config).get("time_stop_minutes", 60)))
    entry = plan["entry"]
    sign = 1.0 if plan["direction"] == "long" else -1.0
    plan["net_if_target"] = round(
        plan["notional"] * plan["target_distance_pct"] / 100.0
        - plan["costs"]["total_cost"], 6)
    plan["net_if_stop"] = round(
        -plan["notional"] * plan["stop_distance_pct"] / 100.0
        - plan["costs"]["total_cost"], 6)
    plan["net_if_liquidation"] = round(-ticket, 6)
    if float(wallet["balance"]) < ticket:
        plan["eligible"] = False
        plan["reasons"] = list(plan["reasons"]) + [
            f"wallet balance {wallet['balance']:.2f} ticket {ticket:.0f} "
            "se kam hai — halt, ticket aadha nahi hoga"]
    return plan


def open_wallet_trade(wallet: dict, signal: dict, config: dict,
                      now: datetime | None = None) -> dict | None:
    """Signal par 20 ticket farzi trade kholo, gates sakht barqarar."""
    cfg = wcfg(config)
    now = now or datetime.now(PKT)
    day = now.strftime("%Y-%m-%d")
    wallet["total_try"] = int(wallet.get("total_try", 0)) + 1
    reasons = []
    if wallet.get("halted"):
        reasons.append(f"wallet halt: {wallet.get('halt_reason')}")
    if wallet.get("open_trade"):
        reasons.append("pehle se khuli trade hai")
    if _day_loss(wallet, day) >= float(cfg.get("daily_loss_limit", 40.0)):
        reasons.append("rozana nuqsan hadd (2 ticket) poori")
    if _trades_on_day(wallet, day) >= int(cfg.get("max_trades_per_day", 10)):
        reasons.append("rozana trade hadd poori")
    plan = wallet_plan(signal, wallet, config)
    if not plan["eligible"]:
        reasons.extend(plan["reasons"])
    wallet.setdefault("signal_log", []).append({
        "at": now.isoformat(), "symbol": signal["symbol"],
        "direction": signal.get("direction", "long"),
        "opened": not reasons, "reasons": reasons,
        "candle_open_time_ms": signal.get("candle_open_time_ms")})
    if reasons:
        return None
    trade = {
        "symbol": signal["symbol"], "direction": plan["direction"],
        "leverage": int(plan["leverage"]), "entry": plan["entry"],
        "stop": plan["stop"], "target": plan["target"],
        "liquidation_price": plan["liquidation_price"],
        "margin": plan["margin"], "notional": plan["notional"],
        "quantity": plan["notional"] / plan["entry"],
        "opened_at": now.isoformat(),
        "entry_candle_open_time_ms": signal.get("candle_open_time_ms"),
        "signal": {k: signal.get(k) for k in (
            "momentum_5m_pct", "volume_ratio_5m", "stop_distance_pct",
            "checks")},
        "order_book_depth": signal.get("order_book_depth"),
        "source": signal.get("source"), "shadow_only": True}
    wallet["open_trade"] = trade
    return {**trade, "plan": plan}


def check_wallet_exit(wallet: dict, candles_1m: list[Candle],
                      config: dict,
                      now: datetime | None = None) -> dict | None:
    """Khuli wallet trade ka exit band 1m candles par, dono simt.

    MAX-HOLD PEHLE (2026-12-26): stop/target/liquidation sirf
    horizon ke andar band candles par; overdue trade horizon par
    aakhri in-horizon band qeemat par time-stop band hogi,
    horizon ke baad ka target jeet nahi ginna jayega. In-horizon
    candle na ho to data_gap nishan, andaza nahi.
    """
    cfg = lcfg(config)
    now = now or datetime.now(PKT)
    trade = wallet.get("open_trade")
    if not trade:
        return None
    opened_dt = datetime.fromisoformat(trade["opened_at"])
    first_clean_ms = int((opened_dt.replace(second=0, microsecond=0)
                          + timedelta(minutes=1)).timestamp() * 1000)
    entry_ms = trade.get("entry_candle_open_time_ms") or 0
    later = sorted(
        [c for c in candles_1m
         if c.open_time_ms is not None
         and c.open_time_ms > entry_ms
         and c.open_time_ms >= first_clean_ms],
        key=lambda c: c.open_time_ms)
    time_stop_minutes = float(cfg.get("time_stop_minutes", 60))
    deadline = opened_dt + timedelta(minutes=time_stop_minutes)
    deadline_ms = int(deadline.timestamp() * 1000)
    in_horizon = [c for c in later
                  if c.open_time_ms + 60_000 <= deadline_ms]
    sign = 1.0 if trade.get("direction", "long") == "long" else -1.0
    exit_price = exit_reason = None
    exit_at = now
    for candle in in_horizon:
        if sign * (candle.open - trade["liquidation_price"]) <= 0:
            exit_price, exit_reason = trade["liquidation_price"], "liquidation"
        elif (candle.low <= trade["stop"] if sign > 0
              else candle.high >= trade["stop"]):
            exit_price, exit_reason = trade["stop"], "stop"
        elif (candle.high >= trade["target"] if sign > 0
              else candle.low <= trade["target"]):
            exit_price, exit_reason = trade["target"], "target"
        if exit_reason:
            exit_at = datetime.fromtimestamp(
                (candle.open_time_ms + 60_000) / 1000, tz=PKT)
            break
    if exit_reason is None:
        if now < deadline:
            return None
        if not in_horizon:
            trade["data_gap"] = True
            trade["data_gap_reason"] = (
                "max-hold guzar gaya, in-horizon band candle nahi")
            trade["max_hold_deadline"] = deadline.isoformat()
            return None
        exit_price, exit_reason = in_horizon[-1].close, "time_stop"
        exit_at = deadline
    holding = max(0.0, (exit_at - opened_dt).total_seconds() / 60.0)
    margin = float(trade["margin"])
    notional = float(trade["notional"])
    costs = trade_costs(notional, margin, config, holding_minutes=holding)
    if exit_reason == "liquidation":
        pnl = -margin
        outcome = "liquidation"
    else:
        gross = sign * notional * (exit_price / trade["entry"] - 1.0)
        pnl = max(gross - costs["total_cost"], -margin)
        outcome = "win" if pnl > 0 else "lose" if pnl < 0 else "breakeven"
    closed = {**trade, "exit": exit_price, "exit_reason": exit_reason,
              "max_hold_deadline": deadline.isoformat(),
              "outcome": outcome, "pnl": round(pnl, 6), "costs": costs,
              "holding_minutes": round(holding, 2),
              "exit_at": exit_at.isoformat()}
    wallet["balance"] = round(float(wallet["balance"]) + pnl, 6)
    wallet["closed_trades"].append(closed)
    wallet["open_trade"] = None
    if wallet["balance"] < float(wcfg(config).get("ticket_margin", 20.0)):
        wallet["halted"] = True
        wallet["halt_reason"] = "balance ticket 20 se kam reh gaya"
    return closed


def wallet_stats(wallet: dict) -> dict:
    closed = wallet["closed_trades"]
    wins = [t for t in closed if t["outcome"] == "win"]
    losses = [t for t in closed if t["outcome"] in ("lose", "liquidation")]
    initial = float(wallet["initial_capital"])
    balance = float(wallet["balance"])
    return {
        "initial_capital": initial, "balance": round(balance, 6),
        "profit": round(balance - initial, 6),
        "ticket_margin": wallet.get("ticket_margin", 20.0),
        "leverage": wallet.get("leverage", 50),
        "total_try": int(wallet.get("total_try", 0)),
        "closed_trades": len(closed), "win": len(wins),
        "lose": len(losses),
        "liquidation": sum(1 for t in closed
                           if t["outcome"] == "liquidation"),
        "breakeven": sum(1 for t in closed
                         if t["outcome"] == "breakeven"),
        "by_direction": {
            d: {"closed": sum(1 for t in closed
                              if t.get("direction", "long") == d),
                "win": sum(1 for t in closed
                           if t.get("direction", "long") == d
                           and t["outcome"] == "win"),
                "lose": sum(1 for t in closed
                            if t.get("direction", "long") == d
                            and t["outcome"] in ("lose", "liquidation")),
                "pnl": round(sum(float(t["pnl"]) for t in closed
                                 if t.get("direction", "long") == d), 6)}
            for d in ("long", "short")},
        "total_costs": round(sum(float(t["costs"]["total_cost"])
                                 for t in closed), 6),
        "open_trade": (wallet["open_trade"]["symbol"]
                       if wallet.get("open_trade") else None),
        "alive": not wallet.get("halted"),
        "halt_reason": wallet.get("halt_reason")}


def wallet_hourly_line(wallet: dict) -> str:
    """Hourly report ki alag satar — Chief ko wallet ek nazar mein."""
    s = wallet_stats(wallet)
    return (f"20$ wallet: shuru {s['initial_capital']:.2f} ab "
            f"{s['balance']:.4f} profit {s['profit']:+.4f} USDT | "
            f"total try {s['total_try']} band {s['closed_trades']} "
            f"win {s['win']} lose {s['lose']} liquidation "
            f"{s['liquidation']} | long band "
            f"{s['by_direction']['long']['closed']} short band "
            f"{s['by_direction']['short']['closed']} | khuli "
            f"{s['open_trade']} | haalat "
            f"{'zinda' if s['alive'] else 'HALT: ' + str(s['halt_reason'])}")
