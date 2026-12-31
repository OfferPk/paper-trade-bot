import unittest
from datetime import datetime, timedelta, timezone
from paper_trade_bot.danger_skills import check_open_trade
PKT=timezone(timedelta(hours=5)); OPEN=datetime(2026,12,31,21,1,tzinfo=PKT)
def ledger():
    return {"open_trade":{"symbol":"XRPUSDT","skill":"falling_market_short","direction":"short",
      "entry":0.7437,"stop":0.753803,"target":0.718443,"opened_at_pkt":OPEN.isoformat(),
      "entry_price_at_pkt":OPEN.isoformat()},"closed_trades":[]}
def candle(o,h,l,c,mins=60):
    t=OPEN+timedelta(minutes=mins)
    return {"open":o,"high":h,"low":l,"close":c,"open_time_ms":int(t.timestamp()*1000)}
class ShortExitTest(unittest.TestCase):
    def test_gap_open_above_stop_fills_at_open(self):
        led=ledger(); closed=check_open_trade(led,[candle(0.7600,0.7650,0.7550,0.7580)],60,now=OPEN+timedelta(hours=3))
        self.assertEqual(closed["exit"],0.7600); self.assertEqual(closed["exit_reason"],"stop_gap_open")
        self.assertEqual(closed["outcome"],"lose")
    def test_stop_and_target_same_candle_stop_first(self):
        led=ledger(); closed=check_open_trade(led,[candle(0.7450,0.7600,0.7100,0.7300)],60,now=OPEN+timedelta(hours=3))
        self.assertEqual(closed["exit"],0.753803); self.assertEqual(closed["exit_reason"],"stop")
if __name__=="__main__": unittest.main()
