"""Chief hukm 2026-12-30 14:20 PKT: naya $1000 paper portfolio naye siry se.
Danger strategy jaari. Har trade win/lose GitHub library folder
docs/library/portfolio.json mein, mobile app docs/index.html wahi parhti hai.
Sirf farzi paisa, asal paisa/login/order kabhi nahi. Fake record nahi:
portfolio danger ledger ke asal trades se sync hota hai, start ke baad walay."""
from __future__ import annotations
import json
from datetime import datetime, timezone, timedelta
from pathlib import Path
from .reset import save_cohorts
PKT=timezone(timedelta(hours=5)); ROOT=Path(__file__).resolve().parents[2]
START_BALANCE=1000.0
LIBRARY=ROOT/"docs"/"library"/"portfolio.json"
def new_portfolio(now=None):
    now=now or datetime.now(PKT)
    return {"paper_only":True,"warning":"Sirf farzi paisa, asal paisa/login/order kabhi nahi. Munafa zamanat nahi.",
      "chief_order_pkt":"2026-12-30T14:20:00+05:00","started_at_pkt":now.isoformat(),
      "strategy":"danger_skills (liquidity_sweep_divergence gate-pass, baqi shadow)",
      "currency":"USDT farzi","start_balance":START_BALANCE,"balance":START_BALANCE,
      "total_trade":0,"total_win":0,"total_lose":0,"total_breakeven":0,
      "gross_pnl":0.0,"costs":0.0,"net_pnl":0.0,"open_trade":None,"closed_trades":[],
      "updated_at_pkt":now.isoformat()}
def load_portfolio(path=None):
    p=Path(path or LIBRARY)
    if p.exists():
        d=json.loads(p.read_text(encoding="utf-8"))
        if d.get("start_balance")==START_BALANCE: return d
    return new_portfolio()
def _key(t): return f"{t.get('symbol')}|{t.get('opened_at_pkt')}|{t.get('entry')}"
def sync_portfolio(portfolio,danger,now=None):
    """Danger ledger se idempotent sync. Start se pehle ki trade shamil nahi."""
    now=now or datetime.now(PKT); start=portfolio["started_at_pkt"]
    known={_key(t) for t in portfolio.get("closed_trades",[])}
    for t in danger.get("closed_trades",[]):
        if t.get("opened_at_pkt","")>=start and _key(t) not in known:
            portfolio["closed_trades"].append(t); known.add(_key(t))
    op=danger.get("open_trade")
    portfolio["open_trade"]=op if op and op.get("opened_at_pkt","")>=start else None
    closed=portfolio["closed_trades"]
    portfolio["total_trade"]=len(closed)+(1 if portfolio["open_trade"] else 0)
    portfolio["total_win"]=sum(1 for t in closed if t.get("outcome")=="win")
    portfolio["total_lose"]=sum(1 for t in closed if t.get("outcome")=="lose")
    portfolio["total_breakeven"]=sum(1 for t in closed if t.get("outcome")=="breakeven")
    portfolio["gross_pnl"]=round(sum(t.get("gross_pnl",0) for t in closed),6)
    portfolio["costs"]=round(sum(t.get("costs",0) for t in closed),6)
    portfolio["net_pnl"]=round(sum(t.get("pnl",0) for t in closed),6)
    portfolio["balance"]=round(START_BALANCE+portfolio["net_pnl"],6)
    portfolio["updated_at_pkt"]=now.isoformat()
    return portfolio
def save_portfolio(portfolio,path=None):
    p=Path(path or LIBRARY); p.parent.mkdir(parents=True,exist_ok=True)
    save_cohorts(str(p),portfolio)
def line(p):
    op=p.get("open_trade")
    return (f"Portfolio $1000 farzi (sirf danger-skill trades, cohort alag): balance {p['balance']:.4f} total trade {p['total_trade']} "
            f"win {p['total_win']} lose {p['total_lose']} net {p['net_pnl']:+.4f} "
            f"khuli {op['symbol']+' '+op['direction'] if op else 'koi nahi'}")
