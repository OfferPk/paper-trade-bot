# Top 10 Strategies — 50 Traders Common Points + One-by-One Test

Chief hukm 2026-12-27 13:24 PKT: sirf PUBLIC data, private kabhi nahi. One by one trader strategy paper test, phir agla, improvement exact ginti. 13:31 PKT: 16 verified traders common strategy DEFAULT, paper currency 1000 se 10000, purani ginti alag mehfooz, naya/purana balance saaf.

Generated: 2026-12-27T13:37:14.020620+05:00 | Sirf paper/shadow farzi paisa, asal order/login kabhi nahi.

## Tareeqa (parameter ghumaya nahi)

- ek saal band candles 10 coins, entry agli open, stop pehle, margin20 lev5 notional100, fees+slippage+funding baseline jaisay, walk-forward 70/30, parameter ghumaya nahi
- Coins: BTCUSDT, ETHUSDT, SOLUSDT, BNBUSDT, XRPUSDT, LINKUSDT, AEROUSDT, NEARUSDT, CRVUSDT, HYPEUSDT (AERO/HYPE listing baad ki, candles kam — andaza nahi)
- Source: Binance public mirror 15m band candles; 60m unhi se aggregate mukammal bucket.
- Har rule pehle se tay code mein (`src/paper_trade_bot/trader_strategies.py`); asal trader timeframe aksar din/hafta tha, 15m/1H adaptation hai, asal strategy ka dawa nahi.
- Gate: OOS Gross PF>=1.25, Net PF>=1.15, expectancy>0. Gate pass na ho to checklist mein naya qaida nahi.

## 50 traders mein common points (exact frequency)

| Theme | Traders | % |
|---|---:|---:|
| cut_losses_fast | 22/50 | 44.0 |
| small_risk_per_trade | 20/50 | 40.0 |
| moving_average_filter | 20/50 | 40.0 |
| trend_following | 17/50 | 34.0 |
| macro_liquidity | 11/50 | 22.0 |
| concentration_conviction | 10/50 | 20.0 |
| risk_failure_leverage | 10/50 | 20.0 |
| let_winners_run | 9/50 | 18.0 |
| systematic_mechanical | 9/50 | 18.0 |
| contrarian_fade_crowd | 6/50 | 12.0 |
| volume_confirmation | 5/50 | 10.0 |
| never_average_down | 4/50 | 8.0 |

Sabak saaf hai: haar jald kaato, risk chhota, moving-average trend filter, trend/breakout ke saath, jeet ko asymmetric daudne do. Volume tasdeeq library text mein kam aaya (5/50) lekin hamaray apnay saboot mein volume>=3 baseline ko behtar rakhta hai.

## 16 verified case walay traders

Paul Tudor Jones, George Soros, Stanley Druckenmiller, David Tepper, Larry Williams, Andrew Krieger, GCR (Gigantic Rebirth), Dan Morehead, Ari Paul, Su Zhu, Victor Niederhoffer, Nick Leeson, Bill Hwang, James Cordier, Karen Bruton, Navinder Singh Sarao

| Theme (verified 16) | Traders |
|---|---:|
| risk_failure_leverage | 8/16 |
| concentration_conviction | 6/16 |
| cut_losses_fast | 5/16 |
| small_risk_per_trade | 4/16 |
| let_winners_run | 4/16 |
| macro_liquidity | 4/16 |
| moving_average_filter | 3/16 |
| contrarian_fade_crowd | 3/16 |
| trend_following | 2/16 |
| systematic_mechanical | 1/16 |
| volume_confirmation | 0/16 |
| never_average_down | 0/16 |

In 16 mein failure/illegal cases bhi hain (Su Zhu, Niederhoffer, Leeson, Hwang, Cordier, Bruton, Sarao) — un ki strategy copy nahi, ANTI-RULE hai: leverage concentration mana, averaging down mana, loss chhupana mana, spoofing hamesha mana. Default strategy jeetnay walon ke common points ka synthesis hai: EMA50/200 trend + EMA20 pullback reclaim + volume>=1.5 + Williams %R extreme against nahi, stop 1.5ATR, target 2.5R, risk 1% equity, leverage cap 5x. Config mein `default_strategy: verified16_default` set hai.

## 10 best strategies (published rule jo candle par ban sakay) + default

1. **Jesse Livermore** — close prior-20 high/low paar + EMA50/200 trend agree + volume>=1.5; stop 1.5ATR, target 2R, hold 24h  
   Note: asal pivotal point dinon par tha; 15m/1H adaptation
2. **Paul Tudor Jones** — close EMA200 reclaim/cross sahi simt + volume>=1; stop 1.5ATR, target 5R (reported 5:1), hold 7d  
   Note: asal 200-day MA; yahan EMA200 candle par adaptation
3. **Ed Seykota** — EMA20 EMA50 cross + qeemat EMA200 sahi taraf; stop 1.5ATR, target 4R, hold 7d  
   Note: asal EMA crossover/channel; period public nahi, 20/50 aam adaptation
4. **Richard Dennis** — 20-candle breakout; stop 2ATR (2N), exit opposite 10-candle channel ya 6R cap, hold 7d  
   Note: asal 20-day/10-day; candle par wohi ginti
5. **Marty Schwartz** — EMA50/200 trend mein EMA10 reclaim + volume>=1; stop 1ATR, target 2R, hold 24h  
   Note: asal 10-day EMA red/green light adaptation
6. **Mark Minervini** — LONG sirf: EMA50>EMA200, qeemat dono se oopar, tight contraction (10-candle range<2.5ATR) ke baad prior-10 high breakout + volume>=2; stop contraction low ke neechay (cap 2ATR), target 2R, hold 72h  
   Note: SEPA fundamentals candle mein nahi; sirf technical hissa, long-only jaisa asal
7. **William O'Neil** — LONG sirf: EMA50>EMA200 uptrend mein prior-20 high breakout + volume>=2; stop -7.5% (asal 7-8% qaida), target +22.5% (asal 20-25%), hold 7d  
   Note: CAN SLIM fundamentals nahi; sirf breakout/volume/stop/target qaida
8. **Nicolas Darvas** — LONG sirf: tight box (20-candle range<3ATR) top breakout + volume>=2; stop prior-10 low neechay (cap 2.5ATR), target 3R, hold 7d  
   Note: asal box dinon par; candle adaptation, long-only
9. **Linda Raschke** — ADX14>30 + EMA50/200 trend + EMA20 pullback touch pichli 5 mein + reclaim; stop prior-5 swing, target 2R, hold 24h  
   Note: Holy Grail published setup; ADX Wilder hisaab
10. **Larry Williams** — EMA50/200 trend mein Williams %R(14) -80 oopar cross long / -20 neechay cross short + volume>=1.5; stop 1.5ATR, target 2R, hold 24h  
   Note: COT/seasonality candle data mein nahi; sirf %R + volatility/volume hissa — adhoori adaptation saaf

**Default (11th, synthesis): 16 verified common** — DEFAULT: EMA50/200 trend + EMA20 pullback reclaim + volume>=1.5 + Williams %R extreme against nahi; stop 1.5ATR, target 2.5R asymmetry, hold 72h, risk 1% equity, leverage cap 5x, averaging/leverage-concentration mana (failure cases anti-rule)

## One-by-one test natija exact (15m)

| Trader | Band | Win | Lose | Win% | Gross | Costs | Net | Gross PF | Net PF | Expectancy | Max DD | OOS band/net | Gate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| Larry Williams | 2124 | 750 | 1374 | 35.3 | +38.1535 | 305.4246 | -267.2706 | 1.039 | 0.774 | -0.1258 | 273.12 | 638/-85.51 | FAIL |
| Marty Schwartz | 6217 | 2133 | 4084 | 34.3 | +85.1508 | 881.1282 | -795.9758 | 1.044 | 0.681 | -0.1280 | 811.20 | 1866/-213.49 | FAIL |
| 16 verified common | 2016 | 585 | 1431 | 29.0 | +29.5026 | 290.9699 | -261.4667 | 1.029 | 0.784 | -0.1297 | 276.82 | 605/-99.01 | FAIL |
| Linda Raschke | 1986 | 680 | 1306 | 34.2 | +21.5466 | 285.3914 | -263.8443 | 1.024 | 0.755 | -0.1329 | 271.55 | 596/-77.29 | FAIL |
| Paul Tudor Jones | 2539 | 444 | 2095 | 17.5 | +22.2839 | 378.2743 | -355.9898 | 1.015 | 0.805 | -0.1402 | 366.75 | 762/-62.62 | FAIL |
| Mark Minervini | 905 | 304 | 601 | 33.6 | -2.3136 | 131.1843 | -133.4976 | 0.996 | 0.8 | -0.1475 | 137.02 | 272/-48.43 | FAIL |
| Richard Dennis | 7321 | 1881 | 5440 | 25.7 | -113.4684 | 1068.0365 | -1181.5031 | 0.972 | 0.758 | -0.1614 | 1227.84 | 2197/-245.85 | FAIL |
| Jesse Livermore | 5505 | 1840 | 3665 | 33.4 | -118.2340 | 786.4789 | -904.7115 | 0.959 | 0.733 | -0.1643 | 910.53 | 1652/-241.97 | FAIL |
| Ed Seykota | 2624 | 489 | 2135 | 18.6 | -204.5897 | 385.3278 | -589.9169 | 0.867 | 0.682 | -0.2248 | 590.16 | 788/-146.97 | FAIL |
| Nicolas Darvas | 656 | 155 | 501 | 23.6 | -70.9176 | 98.6152 | -169.5326 | 0.881 | 0.747 | -0.2584 | 179.87 | 197/-91.61 | FAIL |
| William O'Neil | 411 | 153 | 258 | 37.2 | -298.7427 | 117.1935 | -415.9361 | 0.802 | 0.735 | -1.0120 | 555.01 | 124/-490.36 | FAIL |

## One-by-one test natija exact (60m / 1H)

| Trader | Band | Win | Lose | Win% | Gross | Costs | Net | Gross PF | Net PF | Expectancy | OOS band/net | Gate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| Ed Seykota | 752 | 178 | 574 | 23.7 | +148.5887 | 126.2350 | +22.3537 | 1.17 | 1.023 | +0.0297 | 226/+22.91 | FAIL |
| William O'Neil | 195 | 76 | 119 | 39.0 | +59.4315 | 58.4487 | +0.9827 | 1.098 | 1.002 | +0.0050 | 59/-16.63 | FAIL |
| Jesse Livermore | 1484 | 551 | 933 | 37.1 | +201.2107 | 223.2600 | -22.0493 | 1.139 | 0.986 | -0.0149 | 446/-6.81 | FAIL |
| Nicolas Darvas | 193 | 52 | 141 | 26.9 | +29.8751 | 34.3888 | -4.5136 | 1.093 | 0.987 | -0.0234 | 58/-32.14 | FAIL |
| 16 verified common | 595 | 190 | 405 | 31.9 | +53.4375 | 93.0887 | -39.6513 | 1.087 | 0.942 | -0.0666 | 179/+7.91 | FAIL |
| Marty Schwartz | 1816 | 644 | 1172 | 35.5 | +79.3290 | 266.5450 | -187.2160 | 1.068 | 0.859 | -0.1031 | 545/-6.79 | FAIL |
| Richard Dennis | 2092 | 615 | 1477 | 29.4 | +64.5059 | 344.4375 | -279.9316 | 1.028 | 0.891 | -0.1338 | 628/-129.42 | FAIL |
| Larry Williams | 557 | 199 | 358 | 35.7 | -13.4185 | 84.7013 | -98.1198 | 0.975 | 0.835 | -0.1762 | 168/-20.54 | FAIL |
| Paul Tudor Jones | 661 | 110 | 551 | 16.6 | -47.0990 | 115.2700 | -162.3690 | 0.942 | 0.82 | -0.2456 | 199/-74.54 | FAIL |
| Mark Minervini | 245 | 76 | 169 | 31.0 | -25.6620 | 39.4100 | -65.0720 | 0.923 | 0.819 | -0.2656 | 75/-26.61 | FAIL |
| Linda Raschke | 507 | 164 | 343 | 32.3 | -59.3276 | 76.8413 | -136.1689 | 0.872 | 0.735 | -0.2686 | 153/-12.18 | FAIL |

## Baseline se muqabla / improvement saboot

Hamari maujooda 15m cohort strategy: band 597, win 225, lose 372, gross +45.5982, costs 85.5314, net -39.9330, expectancy -0.0669 (OKX data, volume>=3 sakht gate).

**Sach: 15m par koi trader strategy baseline se behtar nahi** — sab ki expectancy baseline -0.0669 se zyada manfi hai, kyunke ye rules zyada trade letay hain aur costs gross kha jati hain. **1H par asal improvement nazar aata hai:** Seykota EMA cross net +22.3537, expectancy +0.0297, OOS net +22.9101 (Gross PF 1.205, Net PF 1.071 — gate ke qareeb lekin FAIL); O'Neil 60m net +0.9827; Livermore 60m expectancy -0.0149 aur Darvas -0.0234 baseline se kam manfi. Matlab bara timeframe + trend-following hi sahi simt hai, 15m par zyada trade fees mein haarta hai. **Koi gate pass nahi, is liye checklist mein koi naya qaida sabit keh kar nahi joda gaya.** Default strategy Chief hukm par set hai lekin paper trial + profit gate ke andar hi chalegi.

## Naya paper hisaab 1000 se 10000 (purana alag mehfooz)

- Naya ledger: `data/paper_1000_to_10000.json`, balance abhi **1000.0000**, target **10000**, band **0**, default `verified16_default`.
- Purana snapshot (haath nahi lagaya): live spot 1000 band 0; wallet_20 159.598448 band 12 win 3 lose 9; cohorts 15/30/60 band 0; 50x 7.723118 band 29; 100x 6.853008 band 15; daily 10->100 alag cohort.

- Backtest simulation 15m (live balance nahi): 1000 -> **145.3742**, profit/loss -854.6258, band 993 win 307 lose 686, gross +274.6403, costs 1129.2661, max DD 862.45, target hit: NAHI (risk 1%/trade, ek waqt ek position, compounding).

- Backtest simulation 60m (live balance nahi): 1000 -> **895.8228**, profit/loss -104.1772, band 262 win 84 lose 178, gross +205.1578, costs 309.3350, max DD 272.29, target hit: NAHI (risk 1%/trade, ek waqt ek position, compounding).

Sach: ek saal peechay default strategy 1000 ko 10000 nahi le gayi, dono timeframe manfi rahe. 10000 hadaf hai, zamanat nahi; aagay ka saboot paper trial ki exact ginti degi.

## Jo test nahi ho sakay (jhoota proxy nahi banaya)

- **George Soros**: reflexivity/macro peg — fundamental catalyst, candle rule nahi
- **Stanley Druckenmiller**: liquidity/central-bank regime — macro data chahiye
- **Jim Simons**: statistical models band; public rule nahi
- **Ray Dalio**: debt-cycle macro model / risk parity portfolio
- **David Tepper**: distressed claims + policy backstop
- **Steve Cohen**: catalyst/information edge
- **Ken Griffin**: convertible arbitrage / pod risk book
- **Arthur Hayes / Raoul Pal / Willy Woo / Cobie / Kang / Novogratz / Morehead / Samani / Ari Paul / GCR / Hsaka**: macro/on-chain/valuation thesis — candle rule imandari se nahi banta
- **Tom Sosnoff / Cordier / Bruton / Niederhoffer**: options premium selling — options data chahiye
- **Su Zhu / Hwang / Leeson / Sarao**: risk/legal failure cases — warning, strategy nahi
- **Paul Rotter / Tom Baldwin**: order-book/pit scalping — tick data chahiye, candle nahi

## Files

- `data/trader_strategy_backtest.json` — har strategy/timeframe/coin exact hisaab
- `data/trader_library.json` — 50 traders + common themes + paper_test natija jura hua
- `data/paper_1000_to_10000.json` — naya alag ledger
- Command: `python3 -m paper_trade_bot trader-strategies`

