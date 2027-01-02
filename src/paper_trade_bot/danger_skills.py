"""Doobti khatarnak market skill — Chief hukm 2026-12-28 21:04 PKT.
Woh trade jo koi aur na dekhay: girti market short, oversold bounce,
capitulation reversal, leader girnay sympathy short, volume spike
reversal, hidden divergence / liquidity sweep.
Pehle offline backtest + alag shadow ledger. Saboot baghair entry
qaida nahi badla, gates naram nahi. Sirf farzi paisa."""
from __future__ import annotations
import json
from datetime import datetime, timezone, timedelta
from pathlib import Path
from .reset import NOTIONAL, MARGIN, LEVERAGE, LIVE_MARGIN, LIVE_NOTIONAL, _costs, aggregate, backtest_gate, summarize_cohort, save_cohorts
from .trader_strategies import _indicators, fetch_all, _split
PKT = timezone(timedelta(hours=5)); ROOT = Path(__file__).resolve().parents[2]
SKILLS = [
 ("falling_market_short","Girti market short: EMA50<200, qeemat EMA200 neechay, EMA20 reclaim fail short, volume>=1.5"),
 ("oversold_bounce","Oversold bounce: RSI<25 se oopar palta, qeemat EMA10 oopar, volume>=1.5, trend ke against is liye chhota hold"),
 ("capitulation_reversal","Capitulation: 8 candle mein >=6% girawat, volume>=3, lambi neechay wick, close range ke oopar hissay mein"),
 ("sympathy_short_lagging","Leader girnay sympathy short: BTC 4 candle >=2% gira, coin abhi <=1% gira, EMA50<200"),
 ("volume_spike_reversal","Volume spike reversal: volume>=4, qeemat nayi low, close candle range ke oopar 40% mein"),
 ("liquidity_sweep_divergence","Liquidity sweep + hidden divergence: prior low sweep karke close oopar, RSI pehle low se oopar"),
]
def _sig(d,sd,rr,h): return {"direction":d,"stop_dist":sd,"rr":rr,"hold_hours":h}
def signal_for(key,candles,ind,i,btc=None,live=False):
    # Backtest mein agli candle ki open par entry hoti hai, is liye
    # wahan i ke baad ek candle lazmi hai. Live scan mein candles
    # sirf band hoti hain (fetch incomplete gira deta hai) aur entry
    # live ticker par hai, is liye signal aakhri band candle (i) par
    # banta hai — us se pehli candle par banana signal ko ek poori
    # candle purana kar deta tha (Claude CFO 2027-01-01, XRP jaanch:
    # 0.7513 asal mein 19:00 candle ka close tha, entry 21:01 par).
    if i<210 or i>=len(candles) or (not live and i+1>=len(candles)): return None
    x,p=ind[i],ind[i-1]
    if x["atr"] is None or x["volume_ratio"] is None or x["rsi"] is None: return None
    c=float(candles[i]["close"]); pc=float(candles[i-1]["close"]); atr,vol=x["atr"],x["volume_ratio"]
    dn=x["ema50"]<x["ema200"] and c<x["ema200"]
    hi,lo=float(candles[i]["high"]),float(candles[i]["low"]); rng=max(hi-lo,1e-12)
    if key=="falling_market_short":
        touched=any(float(candles[j]["high"])>=ind[j]["ema20"]*0.999 for j in range(i-5,i))
        if dn and touched and pc>=p["ema20"] and c<x["ema20"] and vol>=1.5 and x["rsi"]>30:
            return _sig("short",1.5*atr,2.5,48)
    elif key=="oversold_bounce":
        if p["rsi"] is not None and p["rsi"]<25 and x["rsi"]>=25 and c>x["ema10"] and vol>=1.5:
            return _sig("long",1.2*atr,2.0,24)
    elif key=="capitulation_reversal":
        start=float(candles[i-8]["close"])
        if start>0 and c/start-1<=-0.06 and vol>=3 and (c-lo)/rng>=0.6 and lo<min(float(candles[j]["low"]) for j in range(i-8,i)):
            return _sig("long",1.5*atr,2.5,48)
    elif key=="sympathy_short_lagging":
        if btc is None or i>=len(btc): return None
        bmove=float(btc[i]["close"])/float(btc[i-4]["close"])-1
        cmove=c/float(candles[i-4]["close"])-1
        if bmove<=-0.02 and cmove>=-0.01 and dn and vol>=1.0:
            return _sig("short",1.5*atr,2.0,24)
    elif key=="volume_spike_reversal":
        if vol>=4 and x["prior_low20"] is not None and lo<x["prior_low20"] and (c-lo)/rng>=0.6 and c>pc:
            return _sig("long",1.5*atr,2.0,24)
    elif key=="liquidity_sweep_divergence":
        # sweep prior low, close back above, RSI higher than at prior swing low area
        if x["prior_low20"] is not None and lo<x["prior_low20"] and c>x["prior_low20"] and vol>=2:
            prior_rsi=min((ind[j]["rsi"] for j in range(i-20,i) if ind[j]["rsi"] is not None),default=None)
            if prior_rsi is not None and x["rsi"]>prior_rsi+5:
                return _sig("long",1.5*atr,2.5,48)
    return None
def backtest(key,candles,tf,btc=None):
    ind=_indicators(candles); trades=[]; signals=0; last_loss=None; i,n=210,len(candles)
    flip=max(1,int(240/tf)); revenge=max(1,int(120/tf))
    while i<n-1:
        sig=signal_for(key,candles,ind,i,btc)
        if sig is None: i+=1; continue
        signals+=1
        if last_loss and ((sig["direction"]!=last_loss[1] and i-last_loss[0]<flip) or i-last_loss[0]<revenge):
            i+=1; continue
        sign=1.0 if sig["direction"]=="long" else -1.0
        entry=float(candles[i+1]["open"]); stop=entry-sign*sig["stop_dist"]; target=entry+sign*sig["stop_dist"]*sig["rr"]
        max_hold=max(1,int(sig["hold_hours"]*60/tf)); liq=entry*(1-sign*(100/LEVERAGE-0.5)/100)
        exit_price=exit_reason=None; exit_idx=min(i+max_hold,n-1)
        for j in range(i+1,min(i+1+max_hold,n)):
            cj=candles[j]; o,h,l=float(cj["open"]),float(cj["high"]),float(cj["low"])
            if sign*(o-liq)<=0: exit_price,exit_reason=liq,"liquidation"
            elif (l<=stop if sign>0 else h>=stop): exit_price,exit_reason=stop,"stop"
            elif (h>=target if sign>0 else l<=target): exit_price,exit_reason=target,"target"
            if exit_reason: exit_idx=j; break
        if exit_reason is None: exit_price,exit_reason=float(candles[exit_idx]["close"]),"time_stop"
        holding=(exit_idx-i)*tf; costs=_costs(holding)
        if exit_reason=="liquidation": pnl=-MARGIN; gross=pnl+costs
        else: gross=sign*NOTIONAL*(exit_price/entry-1); pnl=max(gross-costs,-MARGIN)
        trades.append({"symbol":candles[i].get("symbol"),"skill":key,"timeframe_minutes":tf,"direction":sig["direction"],"entry":entry,"stop":stop,"target":target,"exit":exit_price,"exit_reason":exit_reason,"pnl":round(pnl,6),"gross_pnl":round(gross,6),"costs":round(costs,6),"opened_at_ms":candles[i+1].get("open_time_ms"),"holding_minutes":holding,"outcome":"win" if pnl>0 else "lose" if pnl<0 else "breakeven"})
        if pnl<0: last_loss=(exit_idx,sig["direction"])
        i=exit_idx+1
    return {"trades":trades,"signals":signals,"candles":n}
def run_all(candles_by_coin,sources):
    out={}
    for key,rule in SKILLS:
        per={}
        for tf,factor in ((15,1),(60,4)):
            all_t=[]; signals=0; per_coin={}
            btc=aggregate(candles_by_coin.get("BTCUSDT",[]),factor)
            for coin,c15 in candles_by_coin.items():
                candles=aggregate(c15,factor)
                r=backtest(key,candles,tf,btc if coin!="BTCUSDT" else None)
                all_t+=r["trades"]; signals+=r["signals"]; per_coin[coin]={"candles":r["candles"],**summarize_cohort(r["trades"])}
            ins,oos=_split(all_t); full=summarize_cohort(all_t); oos_s=summarize_cohort(oos)
            per[f"{tf}m"]={"signals":signals,"full":full,"in_sample":summarize_cohort(ins),"out_of_sample":oos_s,"gate":backtest_gate(oos_s,full),"per_coin":per_coin}
        out[key]={"rule":rule,"per_timeframe":per}
    return {"generated_at_pkt":datetime.now(PKT).isoformat(),"paper_only":True,"method":"ek saal band candles 10 coins entry agli open stop pehle margin20 lev5 fees baseline walk-forward 70/30 parameter ghumaya nahi","sources":sources,"skills":out,"entry_rule_changed":False,"note":"gate pass baghair entry qaida nahi, shadow sirf"}
# shadow ledger
def load_shadow(path=None):
    p=Path(path or ROOT/"data"/"danger_skills.json")
    if p.exists(): return json.loads(p.read_text())
    return {"paper_only":True,"scans":0,"candidates":0,"open_trade":None,"closed_trades":[]}
def save_shadow(path,ledger): save_cohorts(path,ledger)
def scan_shadow(candles_by_symbol,tf,ledger=None,now=None,live_prices=None):
    ledger=ledger if ledger is not None else load_shadow(); now=now or datetime.now(PKT)
    found=[]
    btc=candles_by_symbol.get("BTCUSDT")
    # Market breadth snapshot (Chief 2026-12-31 22:42 PKT): sirf
    # report hai, candidate/entry chunna ya qaida nahi badalta.
    # Fail ho to scan nahi rukta, snapshot khaali rehta hai.
    try:
        from .market_breadth import compute_breadth
        breadth=compute_breadth(candles_by_symbol,tf,now=now)
    except Exception:
        breadth=None
    for symbol,candles in candles_by_symbol.items():
        if len(candles)<212: continue
        ind=_indicators(candles)
        for key,_ in SKILLS:
            sig=signal_for(key,candles,ind,len(candles)-1,btc if symbol!="BTCUSDT" else None,live=True)
            if sig:
                live=(live_prices or {}).get(symbol)
                bar=candles[-1]; bar_open_ms=bar.get("open_time_ms")
                bar_open_at=(datetime.fromtimestamp(int(bar_open_ms)/1000,tz=PKT) if bar_open_ms else None)
                bar_close_at=(bar_open_at+timedelta(minutes=int(tf)) if bar_open_at else None)
                found.append({"symbol":symbol,"skill":key,**sig,"timeframe_minutes":tf,"signal_bar_open_at_pkt":bar_open_at.isoformat() if bar_open_at else None,"signal_bar_close_at_pkt":bar_close_at.isoformat() if bar_close_at else None,"signal_age_seconds":round((now-bar_close_at).total_seconds(),1) if bar_close_at else None,"decision_price":(float(live["price"]) if live else None),"entry_price_basis":"live_ticker" if live else "live_qeemat_nahi_entry_band","entry_price_source":live.get("source") if live else None,"entry_price_at_pkt":live.get("fetched_at_pkt") if live else None,"market_breadth":breadth})
    _open=ledger.get("open_trade")
    if _open and _open.get("symbol") in candles_by_symbol:
        check_open_trade(ledger,candles_by_symbol[_open["symbol"]],tf,now=now)
    ledger["scans"]=ledger.get("scans",0)+1; ledger["candidates"]=ledger.get("candidates",0)+len(found)
    ledger["last_scan"]={"at_pkt":now.isoformat(),"timeframe_minutes":tf,"found":found}
    opened=None
    live_found=[f for f in found if f.get("decision_price")]
    if live_found and not ledger.get("open_trade"):
        f=live_found[0]; sign=1 if f["direction"]=="long" else -1; entry=f["decision_price"]
        opened={"symbol":f["symbol"],"skill":f["skill"],"direction":f["direction"],"timeframe_minutes":tf,"entry":entry,"stop":entry-sign*f["stop_dist"],"target":entry+sign*f["stop_dist"]*f["rr"],"margin":LIVE_MARGIN,"notional":LIVE_NOTIONAL,"leverage":LEVERAGE,"size_basis":"chief_2027-01-01_margin_50_100","hold_hours":f.get("hold_hours"),"opened_at_pkt":now.isoformat(),"signal_bar_open_at_pkt":f.get("signal_bar_open_at_pkt"),"signal_bar_close_at_pkt":f.get("signal_bar_close_at_pkt"),"signal_age_seconds":f.get("signal_age_seconds"),"entry_price_basis":"live_ticker","entry_price_source":f.get("entry_price_source"),"entry_price_at_pkt":f.get("entry_price_at_pkt"),"market_breadth":f.get("market_breadth"),"risk_usdt":round(abs(f["stop_dist"])/entry*LIVE_NOTIONAL,6) if entry else None,"est_cost_usdt":round(_costs(0,LIVE_NOTIONAL),6),"cost_to_risk":round(_costs(0,LIVE_NOTIONAL)/(abs(f["stop_dist"])/entry*LIVE_NOTIONAL),4) if entry and f["stop_dist"] else None,"paper_only":True}
        ledger["open_trade"]=opened
    return ledger,found,opened

HOLD_HOURS = {"falling_market_short":48,"oversold_bounce":24,"capitulation_reversal":48,
 "sympathy_short_lagging":24,"volume_spike_reversal":24,"liquidity_sweep_divergence":48}
def check_open_trade(ledger,candles,tf,now=None):
    """Live danger shadow exit — backtest wala max-hold, horizon bounded.

    Claude Report #43: backtest mein hold_hours hai, live mein exit check
    gayab tha — jorna bug fix hai, qaida tabdeeli nahi. Stop/target sirf
    entry ke baad aur deadline ke andar band candles par; horizon ke baad
    wala stop/target kabhi nahi gina jata, data na ho to data_gap.
    exit_at candle close boundary hai, andar ka lamha nahi banaya jata:
    exit_bar_open_at/close_at/interval/exit_detected_at alag fields.
    """
    now=now or datetime.now(PKT); trade=ledger.get("open_trade")
    if not trade: return None
    opened=datetime.fromisoformat(trade.get("entry_price_at_pkt") or trade["opened_at_pkt"])
    hold=HOLD_HOURS.get(trade.get("skill"),48); deadline=opened+timedelta(hours=hold)
    sign=1.0 if trade["direction"]=="long" else -1.0; tf_ms=tf*60_000
    in_horizon=sorted([c for c in candles if (c.get("open_time_ms") or 0)>int(opened.timestamp()*1000)
        and (c.get("open_time_ms") or 0)+tf_ms<=int(deadline.timestamp()*1000)],key=lambda c:c["open_time_ms"])
    exit_price=exit_reason=None; exit_bar=None
    for c in in_horizon:
        o,h,l=float(c["open"]),float(c["high"]),float(c["low"])
        # Claude 2026-12-31 23:05: gap-open stop se paar ho to fill open par,
        # stop par nahi (short: open stop se oopar; long: open stop se neechay).
        # Ek hi candle mein stop+target hon to stop pehle (neechay tartib).
        if (o<=trade["stop"] if sign>0 else o>=trade["stop"]): exit_price,exit_reason=o,"stop_gap_open"
        elif l<=trade["stop"] if sign>0 else h>=trade["stop"]: exit_price,exit_reason=trade["stop"],"stop"
        elif h>=trade["target"] if sign>0 else l<=trade["target"]: exit_price,exit_reason=trade["target"],"target"
        if exit_reason: exit_bar=c; break
    if exit_reason is None:
        if now<deadline: return None
        if not in_horizon:
            trade["data_gap"]=True; trade["data_gap_reason"]="max-hold guzra, in-horizon band candle nahi"; return None
        exit_bar=in_horizon[-1]; exit_price,exit_reason=float(exit_bar["close"]),"time_stop"
    exit_close=datetime.fromtimestamp((exit_bar["open_time_ms"]+tf_ms)/1000,tz=PKT)
    holding=max(0.0,(exit_close-opened).total_seconds()/60.0)
    margin=float(trade.get("margin",MARGIN))
    notional=float(trade.get("notional",margin*float(trade.get("leverage",LEVERAGE))))
    costs=_costs(holding,notional)
    gross=sign*notional*(exit_price/trade["entry"]-1.0); pnl=max(gross-costs,-margin)
    closed={**trade,"exit":exit_price,"exit_reason":exit_reason,"outcome":"win" if pnl>0 else "lose" if pnl<0 else "breakeven",
      "pnl":round(pnl,6),"gross_pnl":round(gross,6),"costs":round(costs,6),"holding_minutes":round(holding,2),
      "hold_hours":hold,"max_hold_deadline_pkt":deadline.isoformat(),"exit_at":exit_close.isoformat(),
      "exit_bar_open_at":datetime.fromtimestamp(exit_bar["open_time_ms"]/1000,tz=PKT).isoformat(),
      "exit_bar_close_at":exit_close.isoformat(),"exit_bar_interval_minutes":tf,"exit_detected_at":now.isoformat(),
      "evidence_bucket":"delayed_signal"}
    ledger.setdefault("closed_trades",[]).append(closed); ledger["open_trade"]=None
    return closed
def line(ledger,found):
    s=summarize_cohort(ledger.get("closed_trades",[]))
    return f"Danger skill shadow: found {len(found)} band {s['closed']} win {s['win']} lose {s['lose']} net {s['net_pnl']:+.4f} khuli {ledger.get('open_trade')}"
def main():
    candles,sources=fetch_all(); report=run_all(candles,sources)
    (ROOT/"data"/"danger_skills_backtest.json").write_text(json.dumps(report,indent=1,ensure_ascii=False),encoding="utf-8")
    for k,v in report["skills"].items():
        for tf in ("15m","60m"):
            f=v["per_timeframe"][tf]["full"]; o=v["per_timeframe"][tf]["out_of_sample"]; g=v["per_timeframe"][tf]["gate"]
            print(k,tf,"band",f["closed"],"win",f["win"],"lose",f["lose"],"gross",f["gross_pnl"],"costs",f["costs"],"net",f["net_pnl"],"exp",f["expectancy"],"OOSnet",o["net_pnl"],"gate",g["passed"])
    return report
if __name__=="__main__": main()
