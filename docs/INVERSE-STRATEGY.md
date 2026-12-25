# Ulta / Short-Long Refine Strategy + 20 Dollar Wallet

Chief hukm 2026-12-26 02:35-02:36 PKT: short long dono mein try
karo, strategy refine karo; 30 total 7 win 23 lose ka matlab
against wala winner hai, hadaf 23 win 7 lose. Is baar har trade
20 dollar ticket, end par wallet check.

Sakht hadd: sirf paper/shadow farzi paisa. Asal paisa, account,
order, exchange login ya API key kabhi nahi jab tak Chief khud
real ka hukm na dein aur pass shartein poori hon. Risk, daily
loss, kill-switch aur liquidation accounting sakht barqarar.
23/7 hadaf hai, zamanat nahi.

## Ginti tasdeeq

- Chief ke hukm ke waqt (02:35 PKT): kul band 30, win 7, lose 23
  — ledger se bilkul mila (live 0, challenge 5 band 2 win 3 lose,
  50x 17 band 4 win 13 lose, 100x 8 band 1 win 7 lose).
- Hisaab chaltay doran TIA ki dono sleeve trades target par band
  huin, is liye ulta report 32 band (9 win 23 lose) par bani.

## Ulta post-mortem natija (asal band 1m candles)

Tareeqa: wohi entry waqt/price, stop/target faasla mirror short,
wohi time-stop (leverage 60 minute, challenge 4 ghantay),
fees/slippage/funding/liquidation samet, ek candle mein
stop+target dono hon to stop pehle. Candle source Binance public
mirror historical 1m, na milay to OKX, phir MEXC; data na milay
to data_gap, andaza nahi. Poori table `data/inverse_postmortem.json`
aur `inverse-report` command mein hai.

- Asal long (32 band): win 9, lose 23, net **-4.2998 USDT**,
  expectancy -0.1344, profit factor 0.33.
- Ulta short (29 resolved, 3 data_gap): win 12, lose 17,
  liquidation 0, net **-1.8610 USDT**, expectancy -0.0642,
  profit factor 0.54.
- Ledger ke hisaab se ulta: challenge 5/5 win 2 lose 3 net
  +0.0930 PF 1.79; 50x 16/18 win 7 lose 9 net -0.7643 PF 0.63;
  100x 8/9 win 3 lose 5 net -1.1897 PF 0.36.
- Asal 23 haar mein se ulta resolved 20, ulta jeet 12; asal 9
  jeet ki 9 ki 9 ulta haar huin.

### Saboot se wajah

1. **Sirf ulta karna kaafi nahi.** Ulta gross PnL fees se pehle
   +0.1985 USDT tha, magar kul costs 2.0595 USDT kha gaye, net
   -1.8610 raha. Fees hi asal dushman hain, khaas 100x par jahan
   costs margin ka takreeban 14% hain.
2. **Stop/target asymmetry.** Ausat stop faasla 0.65%, target
   0.98% — ulta stop qareeb hai is liye pehle lagta hai; jeet
   seedhi 23/7 nahi banti. Ulta exit: target 10, stop 13,
   time-stop 6.
3. **Entry late / top par.** Leverage entry par 5m momentum ausat
   +0.64% (15 minute mein) aur volume 4.38 guna tha — coin pehle
   hi bhaag chuka hota tha. 20 distinct signals mein momentum
   0.85% se zyada walay 4 ke 4 haaray. Haar walon ka stop faasla
   ausat 0.41%, jeet walon ka 0.53% — tight stop whipsaw mein
   lagta hai. 4 trades mein dono simt stop laga (noise).
4. Challenge (1h score, 4 ghantay horizon) ulta bhi munafa mein
   raha, scalp leverage dono simt nuqsan mein — masla simt se
   zyada tez chart + fees + late entry hai.

## Nayi refined strategy (shadow)

- **Simt trend se tay:** 5m EMA9/21 jis taraf, wahi simt. Long
  sharaait wohi, short mein sab mirror (EMA9<EMA21, qeemat VWAP
  neechay, momentum <= -0.15%, volume >= 1.5 guna, 3m/1m EMA
  simt ke saath). Sirf band candles.
- **Anti-chase gate:** |5m momentum| > 0.85% ho to reject —
  late entry top par nahi. Config `max_momentum_abs_pct`.
- Cross-exchange tasdeeq gate, friction/target-cost gate, stop
  liquidation safety gate, daily loss hadd, kill-switch — sab
  sakht barqarar, koi qaida naram nahi hua.
- Dream score mein simt diagnostic (`direction`, mirror
  short_stop/short_target) darj hoti hai; challenge spot long
  qaida proof-lock par barqarar hai, short trade challenge mein
  nahi khulti — short leverage aur wallet shadow mein chalti hai.
- Har sleeve/wallet report mein long/short alag ginti aati hai,
  taake hourly report mein ulta/refine natija alag dikhe.

## 20 dollar ticket wallet

- Alag ledger `data/wallet_20.json`, purani sleeves se mix nahi.
- **Shuru 200 USDT farzi** taake 10 ticket ghoom sakein; har
  trade **margin fixed 20 USDT**, haar ke baad ticket nahi
  barhta (martingale mana), balance 20 se kam ho to halt.
- Leverage 50x: 100x par costs margin ka takreeban 14% aur
  liquidation 0.5% ulta move par hai; 50x par costs takreeban
  7% aur liquidation 1.5% par — parakh saaf hogi.
- Rozana nuqsan hadd 40 USDT (2 ticket), rozana zyada se zyada
  10 trades, time-stop 60 minute, fees/funding/liquidation
  exact hisaab har band trade par.
- Hourly satar: `20$ wallet: shuru 200.00 ab ... profit ...
  USDT | total try ... band ... win ... lose ... liquidation
  ... | long band ... short band ... | khuli ... | haalat ...`
- Command: `wallet-report`. Scalp-scan --execute wallet exit
  aur naya signal dono parkhta hai; dry-run ledger nahi badalta.

Pehli wallet trade 2026-12-26 02:38 PKT par 5-minute schedule se
khuli: TIAUSDT long, margin 20, notional 1000, entry 0.2483,
stop 0.247441, target 0.249588, liquidation 0.244576. Wallet
shuru 200.00, ab 200.0000, profit +0.0000, total try 1, band 0.

## Hadd / kami

- Ulta hisaab mein entry MEXC ki hai aur candles zyada tar
  Binance mirror ki — chhota spread farq natijay ko thoda hila
  sakta hai; 3 trades (RIVER, UCN, KAS 100x) data_gap rahay.
- Anti-chase hadd sirf 20 distinct signals ke saboot par hai;
  shadow ginti barhnay par jaiza hoga.
- Asal saboot aagay ki band shadow trades hain, khaas wallet ki
  20 dollar ticket wali ginti. Asal paisa tab hi jab pass
  shartein poori hon aur Chief khud hukm dein.
