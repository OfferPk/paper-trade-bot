import unittest
from datetime import datetime,timezone,timedelta
from paper_trade_bot.portfolio import new_portfolio,sync_portfolio,line
PKT=timezone(timedelta(hours=5))
class T(unittest.TestCase):
 def test_fresh_and_sync(self):
  now=datetime(2026,12,30,14,20,tzinfo=PKT); p=new_portfolio(now)
  self.assertEqual((p["balance"],p["total_trade"],p["total_win"],p["total_lose"]),(1000.0,0,0,0))
  danger={"closed_trades":[
   {"symbol":"OLD","opened_at_pkt":"2026-12-29T15:57:00+05:00","entry":1,"outcome":"win","pnl":9,"gross_pnl":9,"costs":0},
   {"symbol":"NEW","opened_at_pkt":"2026-12-30T15:00:00+05:00","entry":2,"outcome":"lose","pnl":-3.5,"gross_pnl":-3.3,"costs":0.2}],
   "open_trade":{"symbol":"OP","direction":"long","opened_at_pkt":"2026-12-30T16:00:00+05:00","entry":3}}
  sync_portfolio(p,danger,now); sync_portfolio(p,danger,now)
  self.assertEqual((p["balance"],p["total_trade"],p["total_win"],p["total_lose"]),(996.5,2,0,1))
  self.assertIn("total trade 2",line(p))
if __name__=="__main__": unittest.main()
