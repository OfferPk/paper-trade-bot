# Ed Seykota — Trader Case (sirf public published data)

> **Scope / hifazat:** Ye file sirf public published sources par hai. Private account records, stolen data ya jhooti history istemal nahi hui. Jahan exact number public nahi, wahan saaf **not-public** likha hai. Numbers **reported** hain, audited guarantee nahi. Har aham daaway ke saath source link diya hai.

## 1. Naam / pehchan

- **Naam:** Ed Seykota (Edward Arthur Seykota), born 1946 reported. MIT se 1969 mein electrical engineering aur management degrees reported hain. [Source](https://enlightenedstocktrading.com/ed-seykota/)
- **Pehchan:** Early 1970s mein computerized / mechanical trend-following ke pioneer; Jack Schwager ki *Market Wizards* (1989) interview se mashhoor hue; baad mein *The Trading Tribe* (2005) aur apni website par Trading System Project publish kiya. [Source](https://www.tradepiko.com/blog/ed-seykota-trading-strategy)
- **Confidence:** High — ye baatein kai public profiles mein ek jaisi milti hain. [Source](https://kagels-trading.com/blog/ed-seykota/)

## 2. Market

- **Asal market:** Commodity aur financial **futures** — diversified futures portfolio, client money ke liye computerized system. [Source](https://kagels-trading.com/blog/ed-seykota/)
- **Published test examples:** (a) S&P 500 futures par exponential-average crossover, (b) gold futures par support/resistance channel system. Ye teaching/test systems hain; in ko un ki har private trade samajhna durust nahi. [Source](https://openmarketjournal.com/learn/giants/ed-seykota)
- **Confidence:** High.

## 3. Strategy (core)

- **Mechanical trend following:** Trend ki prediction nahi, pehle se tay shuda rule se trend identify karna, usi direction mein rehna, rule exit de to bahar nikalna. [Source](https://enlightenedstocktrading.com/ed-seykota/)
- **Asal asool (un ke mashhoor 5 rules, quoted):** 1) Cut losses, 2) Ride winners, 3) Keep bets small, 4) Follow the rules without question, 5) Know when to break the rules. [Source](https://www.trendfollowing.com/2015/09/28/40-great-quotations-from-ed-seykota/)
- **Ahmiyat ki tartib (quoted):** (1) long-term trend, (2) current chart pattern, (3) buy/sell ki achi jagah. [Source](https://www.newtraderu.com/2021/08/03/ed-seykota-trading-rules/)
- **Confidence:** High for quoted rules (kai jagah ek jaisay quoted); medium for exact private implementation, jo public nahi hai.

## 4. Indicators / tools

### 4.1 Exponential moving average (EMA / exponential lag) crossover
- Seykota ki apni website Trading System Project mein exponential lag ki definition aur computation di hai: `ELt = ELt-1 + dt * (P - ELt-1) / TC`, jahan TC time constant hai. [Source — Seykota ki apni site](https://www.seykota.com/tribe/TSP/EA/Exponential/index.htm)
- Published example: **15-day fast** aur **150-day slow** exponential average, S&P 500 futures, long-only; signal close ke baad, order next open ke liye. [Source](https://maxmarkets.app/strategies/seykota/)
- Usi example mein risk per contract **5 × ATR (average true range)** liya gaya aur position is hisaab se size hui ke risk chosen heat ke barabar ho (example run mein heat 10% of equity reported hai — ye example setting hai, universal rule ke tor par na liya jaye). [Source](https://maxmarkets.app/strategies/seykota/)
- **Confidence:** High for published example; ye parameters har market/timeframe ke liye un ka final private parameter honay ka daawa public source se sabit nahi.

### 4.2 Support / resistance (Donchian-style channel breakout)
- Doosra published system: lamba channel (lagbhag **120 din**) trend direction tay karta hai, chhota channel (lagbhag **30 din**) trade timing deta hai. [Source](https://www.tradepiko.com/blog/ed-seykota-trading-strategy)
- Gold test mein reported best ranges: long channel lagbhag **120–140 din**, short channel **30–40 din**; 100 din se chhota trend channel aur 15 din se chhota trading channel acha kaam nahi karta reported hai. [Source](https://www.tradepiko.com/blog/ed-seykota-trading-strategy)
- **Confidence:** Medium-high — published test ka reported summary hai, live private results nahi.

### 4.3 ATR / volatility-based sizing aur "heat"
- Position size fixed contracts se nahi, risk se tay hoti hai: EMA system mein risk per contract ATR ka multiple hai, is liye wild market mein size chhota aur calm market mein bara hota hai. [Source](https://www.tradepiko.com/blog/ed-seykota-trading-strategy)
- Channel system mein risk entry se protective stop tak ka faasla hai, aur size usi risk budget se nikalta hai. [Source](https://www.tradepiko.com/blog/ed-seykota-trading-strategy)
- Bet-size par un ki published research (Seykota & Druz, 1993, reported summary): returns bet size ke saath takreeban linear barhtay hain, drawdowns bet size ke square ke saath — yani size dugna karna drawdown ko takreeban chaar guna kar sakta hai. [Source](https://tradingprimer.com/wisdom/ed-seykota#sec-4)
- **Confidence:** Medium-high.

> **Note:** Kuch modern websites Seykota system mein ADX filter ya fixed portfolio-heat cap jaisi cheezein jodti hain. Is file mein woh un ke asal published system ke tor par shamil nahi ki gayeen, kyunke is search mein un ka primary public saboot nahi mila. **Confidence: not-public / unverified.**

## 5. Risk qaida

- **10% / 1% rule (quoted):** "Speculate with less than 10% of your liquid net worth. Risk less than 1% of your speculative account on a trade." [Source](https://www.trendfollowing.com/2015/09/28/40-great-quotations-from-ed-seykota/)
- **Ek aur quoted hadood:** "I intend to risk below 5 percent on a trade, allowing for poor executions." Ye 1% wali quote se mukhtalif context ki lagti hai; dono reported quotes hain, in ko mila kar koi naya number andazay se nahi banaya gaya. [Source](https://www.trendfollowing.com/2015/09/28/40-great-quotations-from-ed-seykota/)
- **Protective stop entry ke saath (quoted):** "I set protective stops at the same time I enter a trade. I normally move these stops in to lock in a profit as the trend continues." [Source](https://www.newtraderu.com/2021/08/03/ed-seykota-trading-rules/)
- **Stop ki jagah (quoted):** Entry se pehle stop wahan set karna jahan chart "sours" ho jaye, yani trade idea invalid ho jaye. [Source](https://www.newtraderu.com/2021/08/03/ed-seykota-trading-rules/)
- **Cut losses par zor (quoted):** "The elements of good trading are: 1, cutting losses. 2, cutting losses. And 3, cutting losses." [Source](https://www.trendfollowing.com/2015/09/28/40-great-quotations-from-ed-seykota/)
- **Confidence:** High for quotes; exact live risk % har daur mein kya thi — **not-public**.

## 6. Entry rule

Published systems ke hisaab se (private live entry rule exact **not-public**):

1. **EMA crossover system:** Fast (15-day) average slow (150-day) average ko neechay se cross kar ke upar jaye to buy signal; signal close par confirm, buy next day open par; long-only example. [Source](https://momentumtradingstrategy.com/trading-articles/ed-seykota-the-genius-of-trend-following)
2. **Channel system:** Long-term trend up ho to short-term (lagbhag 30-day) new high par buy; long-term trend down ho to is ka ulta short. [Source](https://www.tradepiko.com/blog/ed-seykota-trading-strategy)
3. **Aam asool:** Entry trend ki direction mein, system signal par — behtar price ke intezaar ya khabar/raaye se signal override karna un ke mashhoor sugar case mein nuqsan ki wajah bana (neechay case dekhein). [Source](https://kagels-trading.com/blog/ed-seykota/)
- **Confidence:** High for published examples.

## 7. Exit rule

1. **EMA crossover system:** Fast average slow average ko cross kar ke neechay aaye to sell signal, next open par exit; is published example mein alag stop-loss nahi tha reported. [Source](https://maxmarkets.app/strategies/seykota/)
2. **Channel system:** Protective stop short-term low ke neechay (long ke liye); price stop se neechay jaye to exit; short ke liye ulta. Stop trend ke saath trail hota hai. [Source](https://www.tradepiko.com/blog/ed-seykota-trading-strategy)
3. **Aam asool:** Winner ko ride karna, loser ko foran kaatna; stop ko trend chaltay hue profit lock karne ke liye qareeb lana (quoted, upar section 5). [Source](https://www.newtraderu.com/2021/08/03/ed-seykota-trading-rules/)
- **Confidence:** High for published examples; private live exit exact **not-public**.

## 8. Mashhoor case(s) — entry / exit / profit / loss

### Case A: $5,000 client account (sab se mashhoor reported record)
- **Entry / shuruaat:** Ek client account **1972 mein $5,000** se shuru reported hai. [Source](https://enlightenedstocktrading.com/ed-seykota/)
- **Result:** **Mid-1988 tak 250,000% se zyada up, cash-on-cash basis**, *Market Wizards* mein reported; kuch secondary sources isay takreeban **$15 million** ke region mein batatay hain. [Source](https://enlightenedstocktrading.com/ed-seykota/)
- **Zaroori qualifications:** Ye ek hi client account hai, interview mein reported hai, **audited public record nahi**; beech mein withdrawals hue jin ki wajah se underlying percentage aur bara hota reported hai. [Source](https://tradingprimer.com/wisdom/ed-seykota#sec-4)
- **Individual trades ki entry/exit prices, dates, per-trade profit/loss:** **not-public** — trade-by-trade record public nahi hai. [Source](https://www.tradepiko.com/blog/ed-seykota-trading-strategy)
- **Confidence:** Medium — number kai sources mein ek jaisa reported hai, lekin primary audited saboot public nahi.

### Case B: Sugar trade — system signal override (mashhoor loss case)
- **System entry signal:** Program ne sugar buy signal diya jab price lagbhag **5 cents** thi reported. [Source](https://kagels-trading.com/blog/ed-seykota/)
- **Asal entry (override ke baad):** Management ne overbought samajh kar signal ignore kiya, pullback ka intezaar kiya jo na aaya, aur aakhir lagbhag **9 cents** par, top ke qareeb, buy kiya reported. [Source](https://kagels-trading.com/blog/ed-seykota/)
- **Exit:** Sell signal bhi ignore kiya gaya reported; exact exit price aur date in public sources mein **not-public**. [Source](https://kagels-trading.com/blog/ed-seykota/)
- **Profit/loss:** Saal ki behtreen trade **loss** mein badal gayi reported; exact loss amount **not-public**. Usi saal system khud takreeban **60% gain** karta reported hai, jabke override ki wajah se kai accounts ne paisa khoya. [Source](https://kagels-trading.com/blog/ed-seykota/)
- **Confidence:** Medium — *Market Wizards* interview ki secondary recounting hai; exact amounts public nahi.

### Case C: 1980 override — apna system chhorna (reported loss)
- **Kya hua:** 1980 mein system zyada volatility ki wajah se zyadatar markets se bahar tha, lekin Seykota ne khud tops/bottoms pick karne ki koshish ki; markets chaltay rahe, "lost a lot" reported, aur kuch arsay ke liye trading chhor di. [Source](https://stansberryresearch.com/health-wealth-bulletin/now-is-not-the-time-to-tinker-with-your-investment-strategy-2)
- **Entry/exit prices aur exact loss amount:** **not-public** in public sources found.
- **Confidence:** Medium-low — secondary source interview quote kar raha hai.

## 9. Sabak bot ke liye (ye hamari application hai, Seykota ka daawa nahi)

1. **Trend filter pehle, entry baad mein:** Bot pehle long-term trend tay karay (EMA crossover ya lamba channel), sirf usi direction mein entry le; range/choppy market mein whipsaw losses expected samjhay, un se ghabra kar rule na badlay.
2. **Prediction band, reaction on:** Top/bottom pick karna ya "overbought hai, pullback aayega" keh kar signal delay karna sugar case wala nuqsan hai — bot signal par mechanical entry le, override ka option hi na ho.
3. **Stop entry ke saath, size risk se:** Har trade se pehle invalidation/stop tay ho; position size ATR ya stop-distance se is tarah niklay ke per-trade risk chhota fixed % rahay (un ki quoted hadood: speculative account ka 1% se kam per trade).
4. **Total heat par cap:** Ek waqt mein kai positions ka majmooi risk bhi cap ho; bet size barhanay se drawdown square ke hisaab se barhta hai reported — leverage/size lalach sab se bara khatra hai.
5. **Winner ride, loser cut:** Fixed chhota take-profit trend system ko kaat deta hai; exit rule (reverse cross / trailing channel stop) hi winner ko chalnay de aur loser ko chhota rakhay. Win rate kam ho sakta hai, expectancy baray winners se aati hai.
6. **Backtest imaandari se:** Published example ki tarah skid/fees ka sakht assumption rakho (buy open–high ke darmiyan, sell open–low ke darmiyan reported example), warna paper result jhoota acha lagega. [Source](https://maxmarkets.app/strategies/seykota/)
7. **Losing streak mein size trim, system band nahi:** Rule badalna ya revenge size barhana mana; pehle se tay shuda size-reduction rule rakho.
8. **Numbers reported samjho, guarantee nahi:** 250,000% wala record audited nahi aur ek account ka hai — bot ki expectation is number se set karna ghalat hoga.

## 10. Sources (ginti: 11)

1. Seykota ki apni site — Trading System Project, Exponential Lag: https://www.seykota.com/tribe/TSP/EA/Exponential/index.htm
2. TradePiko — Ed Seykota strategy profile: https://www.tradepiko.com/blog/ed-seykota-trading-strategy
3. Enlightened Stock Trading — profile aur record qualifications: https://enlightenedstocktrading.com/ed-seykota/
4. Kagels Trading — *Market Wizards* based profile, sugar case: https://kagels-trading.com/blog/ed-seykota/
5. Trend Following — 40 quotations: https://www.trendfollowing.com/2015/09/28/40-great-quotations-from-ed-seykota/
6. New Trader U — trading rules / protective stops: https://www.newtraderu.com/2021/08/03/ed-seykota-trading-rules/
7. MaxMarkets — EMA system explained (15/150, ATR, heat example): https://maxmarkets.app/strategies/seykota/
8. Momentum Trading Strategy — Trading Systems Project summary: https://momentumtradingstrategy.com/trading-articles/ed-seykota-the-genius-of-trend-following
9. TradingPrimer — bet size / heat research aur record fine print: https://tradingprimer.com/wisdom/ed-seykota#sec-4
10. Stansberry Research — 1980 override case: https://stansberryresearch.com/health-wealth-bulletin/now-is-not-the-time-to-tinker-with-your-investment-strategy-2
11. Open Market Journal — published examples (S&P / gold): https://openmarketjournal.com/learn/giants/ed-seykota

## 11. Overall confidence

- **High:** Naam, market (futures), mechanical trend-following strategy, published EMA/channel systems, quoted risk rules.
- **Medium:** $5,000 → 250,000%+ reported account record aur sugar case (interview-reported, audited nahi).
- **Not-public:** Trade-by-trade entry/exit/profit/loss, exact private parameters, exact loss amounts (sugar, 1980), current live performance.
