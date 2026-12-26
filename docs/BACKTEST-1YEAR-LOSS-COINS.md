# Ek Saal Backtest — Loss Coins (Chief hukm 2026-12-26 17:34 PKT)

Sirf paper/shadow. Asal paisa, order, login kabhi nahi. Scan/trade schedule is report se resume nahi hua.

## Loss kyun kiye — saaf jawab

Strategy saal bhar mein bhi haarti hai, sirf in dinon ki qismat nahi. Backtest band 3932, win 1509, lose 2423, win rate 38.4%, net -6409.73 USDT (20 USDT margin 50x ticket par, har coin alag, daily hadd nahi — is liye kul raqam wallet ka andaza nahi, per-trade expectancy asal paimana hai: -1.6301 USDT/trade, margin ka -8.2%). Gross bhi manfi -889.07, costs 5520.66 — yani nuqsan ka 86% costs hain, aur baqi simt/entry ka gross nuqsan. 1.5R target par fees se pehle breakeven win rate 40% hai, hamari 38.4% us se bhi kam hai; fees ke baad aur zyada chahiye.

## Asal hisaab tasdeeq

Kul band 52, win 16, lose 36, net -26.7655, costs 17.1535. Net loss coins 15:

| Coin | Band | Win | Lose | Net | Costs |
|---|---|---|---|---|---|
| AEROUSDT | 7 | 1 | 6 | -10.2645 | 3.0877 |
| BTCUSDT | 4 | 0 | 4 | -5.2357 | 1.7069 |
| ZBCNUSDT | 1 | 0 | 1 | -5.1736 | 1.4050 |
| NEARUSDT | 3 | 0 | 3 | -4.7784 | 1.5339 |
| CRVUSDT | 1 | 0 | 1 | -4.4424 | 1.4006 |
| SUIUSDT | 2 | 0 | 2 | -0.6748 | 0.2025 |
| CTUSDT | 2 | 0 | 2 | -0.5705 | 0.1274 |
| RIVERUSDT | 1 | 0 | 1 | -0.5414 | 0.0681 |
| PENDLEUSDT | 2 | 0 | 2 | -0.5108 | 0.1698 |
| FETUSDT | 2 | 0 | 2 | -0.4077 | 0.1160 |
| KASUSDT | 1 | 0 | 1 | -0.4044 | 0.1321 |
| LTCUSDT | 1 | 0 | 1 | -0.3307 | 0.1057 |
| ZROUSDT | 1 | 0 | 1 | -0.2739 | 0.0674 |
| UCNUSDT | 1 | 0 | 1 | -0.2287 | 0.0641 |
| HYPEUSDT | 5 | 2 | 3 | -0.2271 | 0.4207 |

## Backtest tareeqa aur farq (label)

- Source: Binance data-api.binance.vision public klines, 5m band candles, bina key/login. Range 2025-12-26 se 2026-12-26 PKT; AERO 2026-07-17 se, HYPE 2026-09-24 se data mila (listing baad ki), baqi 8 coins pura saal 105,119 candles har ek.
- Data gap 5 coins: ZBCN, CT, RIVER, KAS, UCN — Binance mirror par listed nahi, MEXC tareekhi startTime nahi deta (sirf haaliya 500), OKX 403. Andaza nahi lagaya.
- Signal band candle par, entry agli candle open (lookahead nahi). Qaiday: 5m EMA9/21 simt long/short, VWAP48, momentum >=0.15% anti-chase <=0.85%, volume >=1.5, learning gate momentum <0.30 block + volume <2 skip, cost cap target >=5 guna cost, stop ATR14 (kam az kam 0.25%), target 1.5R, max-hold 60 minute pehle unconditional, stop pehle agar dono ek candle mein.
- Farq: asal scalp ki 1m/3m tasdeeq, cross-exchange gate, universe selection aur daily hadd is backtest mein nahi — trades zyada hain, natija asal se naram ho sakta hai, phir bhi manfi hai.
- Ticket 20 USDT margin 50x notional 1000. Costs farzi assumption: taker 0.05%+0.05%, slippage 0.02% dono taraf, funding 0.01%/8h prorated. Liquidation maintenance 0.5% assumption (ulta 1.5%).

## Coin wise backtest

| Coin | Candles | Band | Win | Lose | Net | Gross | Costs | PF | Expectancy |
|---|---|---|---|---|---|---|---|---|---|
| AEROUSDT | 46614 | 179 | 66 | 113 | -310.39 | -59.07 | 251.32 | 0.6 | -1.7340 |
| BTCUSDT | 105119 | 36 | 17 | 19 | -19.68 | +30.88 | 50.56 | 0.859 | -0.5466 |
| NEARUSDT | 105119 | 661 | 234 | 427 | -1397.92 | -469.94 | 927.99 | 0.551 | -2.1149 |
| CRVUSDT | 105119 | 417 | 166 | 251 | -582.95 | +2.49 | 585.44 | 0.667 | -1.3980 |
| SUIUSDT | 105119 | 317 | 116 | 201 | -587.91 | -142.87 | 445.04 | 0.577 | -1.8546 |
| PENDLEUSDT | 105119 | 519 | 215 | 304 | -621.86 | +107.00 | 728.86 | 0.708 | -1.1982 |
| FETUSDT | 105119 | 686 | 273 | 413 | -989.17 | -26.07 | 963.11 | 0.666 | -1.4419 |
| LTCUSDT | 105119 | 104 | 36 | 68 | -199.02 | -52.97 | 146.06 | 0.552 | -1.9137 |
| ZROUSDT | 105119 | 945 | 358 | 587 | -1612.14 | -285.28 | 1326.86 | 0.621 | -1.7060 |
| HYPEUSDT | 26802 | 68 | 28 | 40 | -88.68 | +6.75 | 95.43 | 0.699 | -1.3041 |

Kul: band 3932, win 1509, lose 2423, liquidation 0, net -6409.73, gross -889.07, costs 5520.66, PF 0.628, expectancy -1.6301, long 1895 short 2037 (dono manfi: long -2960.96, short -3448.76). Har coin manfi hai, ek bhi munafa nahi.

## Wajah darja bandi

Asal 52 trades primary wajah: stop_qareeb 18 band net -22.0981, kamzor_momentum 7 band 0 win net -16.2545, late_entry 4 net -1.1778, deegar 3 net -0.8444, coin_quality 1 net -0.1098, trend_against 1 net -0.0679, fees 2 net -0.0158, jeet 16 net +13.8028.

Backtest 3932: simt_ghalat_stop 2328 band net -17000.86, target_door_time_stop 62 net -210.63, fees (gross munafa costs kha gayi) 33 net -31.59, jeet 1509 net +10833.36. Momentum band backtest mein farq nahi: 0.30-0.60 expectancy -1.6309 (2010 band), 0.60-0.85 -1.6293 (1922 band) — asal chhotay sample mein 0.60-0.85 munafa tha, saal bhar nahi. Volume >4 expectancy -1.4892, 2-4 -1.6678.

## Counterfactual variants (qaida tabdeeli implement nahi, Chief faisla)

| Variant | Band | Win% | Net | Expectancy | PF |
|---|---|---|---|---|---|
| maujooda | 3932 | 38.4 | -6409.73 | -1.6301 | 0.628 |
| momentum_060_085 | 2018 | 38.1 | -3338.41 | -1.6543 | 0.626 |
| cost_cap_7x | 896 | 37.5 | -1723.26 | -1.9233 | 0.652 |
| target_2R | 9161 | 33.1 | -14180.91 | -1.5480 | 0.613 |
| volume_3 | 1729 | 39.7 | -2454.18 | -1.4194 | 0.664 |
| momentum_060_cost7 | 464 | 38.8 | -766.95 | -1.6529 | 0.694 |
| hold_4h | 3926 | 38.6 | -6398.12 | -1.6297 | 0.637 |
| stop_2atr | 14075 | 38.8 | -20897.91 | -1.4848 | 0.629 |
| target_1R | 659 | 47.2 | -1194.41 | -1.8125 | 0.632 |
| volume3_cost7_mom060 | 184 | 38.0 | -301.38 | -1.6379 | 0.693 |
| anti_chase_060 | 2150 | 38.0 | -3640.51 | -1.6933 | 0.614 |

Koi variant munafa nahi. Sab se kam manfi expectancy volume>=3 (-1.4194, PF 0.664). Momentum 0.60-0.85 akela behtar nahi. Cost cap 7x trades kam karta hai magar expectancy aur manfi. Target 2R/1R, hold 4h, stop 2ATR, anti-chase 0.60 — sab manfi.

## Seekha sabak aur tajweez (amal ke qabil, Chief manzoori par)

1. Ye scalp signal apni maujooda shakal mein edge nahi rakhta: gross bhi manfi hai, sirf fees kam karna kaafi nahi. Tajweez: is signal par nayi trade ki tadaad sakht kam rakho jab tak naya saboot na mile; volume>=3 gate sab se kam nuqsan wala hai.

2. Costs asal qatil hain: per trade 1.40 USDT (margin ka 7%) har trade par. 50x par target kam az kam 0.70% chahiye cost cap se, phir bhi win rate kaafi nahi. Tajweez: leverage ticket chhota ya spot/dream score 80+ wala rasta tarjeeh, scalp sirf seekhne ke liye.

3. Momentum band wala sabak chhotay sample ka tha, saal bhar sabit nahi hua — us par qaida sakht mat karo. Overfit hifazat durust thi.

4. Nayi strategy chahiye to pehle backtest mein gross munafa sabit karo, phir paper. Gross manfi strategy ko gate se munafa nahi banaya ja sakta.


Data file: data/backtest_1year_loss_coins.json. Engine: src/paper_trade_bot/backtest_1year.py, tests tests/test_backtest_1year.py.
