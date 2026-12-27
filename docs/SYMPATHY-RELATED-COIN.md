# Sympathy / Related Coin Tareeqa

Chief hukm 2026-12-28 00:33 PKT (@0x_exit tareeqa manzoor kiya).

## Research / workplan
- Maujooda cohort gates pehle se anti-chase aur volume>=3 rakhte hain;
  gate hadd Chief manzoori baghair nahi badli.
- Related honay ka saboot sector andaza nahi: asal band candles ke
  pichle 60 returns correlation >=0.60.
- Leader: pichli 4 band candles mein >=2% harkat. Leader aur >=2%
  harkat poori kar chukay coin candidate list se bahar.
- Candidate: simt wali harkat <=1% aur leader harkat ke 35% se zyada
  nahi — yani abhi nahi urha.
- Finder sirf candidate deta hai. Alag verifier maujooda cohort
  signal gates aur trader-library checklist parkhta hai; saboot kam
  ya gate fail ho to no trade.
- Entry/decision qeemat aakhri band candle close hai; pehle ki
  harkat ka faida hisaab mein kabhi nahi aata.
- Alag shadow ledger `data/sympathy.json`: scan, candidate,
  approved, rejected, band/win/lose/gross/costs/net exact ginti.
  Margin 20, leverage 5x, sirf farzi paisa.

## 5 proactive hifazatein
1. Exhausted coin bahar, leader ke peechay bhagna band.
2. Finder/verifier alag, finder khud approve nahi kar sakta.
3. Correlation asal data se, kam saboot par no trade.
4. Atomic ledger save, purana hisaab crash mein mehfooz.
5. Ek khuli sympathy trade se zyada nahi, dohra risk band.

Munafa ka waada nahi. Gate tabdeeli sirf saboot aur Chief manzoori par.
