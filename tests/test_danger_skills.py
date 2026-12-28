import unittest
from paper_trade_bot.danger_skills import signal_for, backtest, scan_shadow, SKILLS
def candles(n=260,trend=-0.001,vol=100):
    out=[];p=100
    for i in range(n):
        p*=1+trend; out.append({"symbol":"TESTUSDT","open":p,"high":p*1.002,"low":p*0.998,"close":p,"volume":vol,"open_time_ms":i*900000})
    return out
class T(unittest.TestCase):
    def test_skills_six(self): self.assertEqual(len(SKILLS),6)
    def test_no_lookahead_short(self):
        c=candles(); from paper_trade_bot.trader_strategies import _indicators
        ind=_indicators(c); self.assertIsNone(signal_for("falling_market_short",c,ind,len(c)-1))
    def test_backtest_counts(self):
        r=backtest("oversold_bounce",candles(),"15m" and 15); self.assertIn("trades",r)
    def test_shadow_scan(self):
        led,found,opened=scan_shadow({"TESTUSDT":candles()},60,{"paper_only":True,"scans":0,"candidates":0,"open_trade":None,"closed_trades":[]})
        self.assertEqual(led["scans"],1)
if __name__=="__main__": unittest.main()
