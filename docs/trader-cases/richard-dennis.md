# Richard Dennis — Trader Case (sirf public published data)

> **Scope / hifazat:** Ye file sirf public published sources par hai. Private account records, stolen data ya jhooti history istemal nahi hui. Jahan exact entry/exit price, date ya per-trade profit/loss public nahi mila, wahan saaf **not-public** likha hai. Barray numbers **reported** hain, audited guarantee nahi. Har aham daaway ke saath source link diya hai.

## 1. Naam / pehchan

- **Naam:** Richard J. Dennis, January 1949 mein Chicago mein paida hue reported; commodities speculator, "Prince of the Pit" ke naam se mashhoor hue. [Source](https://en.wikipedia.org/wiki/Richard_Dennis)
- **Shuruaat:** 17 saal ki umar mein Chicago Mercantile Exchange par order runner thay; family se **$1,600** udhaar liye, takreeban $1,200 MidAmerica Commodity Exchange ki seat par lagay aur takreeban **$400** trading ke liye bachay reported. [Source](https://whynext.co/master/richard-dennis-en.html)
- **Pehchan:** 1983–84 mein William Eckhardt ke saath "trading sikhayi ja sakti hai ya nahi" wale tajarbay mein **23 Turtle traders** ko takreeban do haftay train karke apna paisa trade karne diya reported. [Source](https://tradingprimer.com/wisdom/richard-dennis)
- **Confidence:** High — naam, daur aur Turtle experiment kai public sources mein ek jaisay miltay hain. [Source](https://www.algogp.com/library/strategy-styles/turtle-trading-system)

## 2. Market

- **Asal market:** Liquid **futures** markets — interest rates/bonds, currencies, metals, energy aur agricultural commodities; diversification system ka hissa thi, optional nahi. [Source](https://www.algogp.com/library/strategy-styles/turtle-trading-system)
- **Doosri published list** mein stock indices bhi shamil bataye gaye hain; exact market list class/daur ke hisaab se mukhtalif summaries mein thodi badalti hai, is liye ek hi list ko har daur ka final daawa na samjha jaye. [Source](https://theprimetrader.com/articles/turtle-trading)
- **Timeframe:** Daily data par long-term position trading; day trading ya scalping nahi reported. [Source](https://synapsetrading.com/turtle-trading-rules/)
- **Confidence:** High for futures + diversified basket; medium for exact har-daur market list.

## 3. Strategy (core)

- **Mechanical trend following / breakout:** Price ki prediction nahi; market recent range se bahar nayi high/low banaye to usi direction mein entry, aur rule exit de to bahar. [Source](https://whynext.co/master/richard-dennis-en.html)
- **Do parallel systems:** System 1 tez (20-day breakout) aur System 2 slow (55-day breakout), taake filter ki wajah se bara trend miss na ho. [Source](https://synapsetrading.com/turtle-trading-rules/)
- **Jeet ki shakal:** Aksar trades chhotay losses hotay hain; paisa chand lambay trends se banta hai, is liye winner ko jaldi kaatna system ki arithmetic tor deta hai reported. [Source](https://synapsetrading.com/turtle-trading-rules/)
- **Discipline asool (quoted, *Market Wizards* 1989 se reported):** "I always say that you could publish my trading rules in the newspaper and no one would follow them. The key is consistency and discipline." [Source](https://tradingprimer.com/wisdom/richard-dennis)
- **Confidence:** High — published Turtle rules Curtis Faith (original Turtle) ke 2003 *The Original Turtle Trading Rules* se aati hain, jo sab se qareebi primary public source bataya jata hai. [Source](https://synapsetrading.com/turtle-trading-rules/)

## 4. Indicators / tools

### 4.1 Donchian channel breakout (entry/exit signal)
- Entry channel: pichlay **20 din** (System 1) ya **55 din** (System 2) ki highest high / lowest low; price us se bahar trade karay to breakout. [Source](https://theprimetrader.com/articles/turtle-trading)
- Exit channel: System 1 mein **10-day** opposite extreme, System 2 mein **20-day** opposite extreme. [Source](https://www.algogp.com/library/strategy-styles/turtle-trading-system)
- Ye Donchian tradition ka channel breakout hai; published rules mein signal price-based hai, khabar ya fundamental forecast entry ki shart nahi reported. [Source](https://theprimetrader.com/articles/turtle-trading)
- **Confidence:** High.

### 4.2 N — volatility measure (aaj ka ATR)
- **N** = 20-day smoothed average true range; true range = max(high−low, |high−previous close|, |low−previous close|), aur update formula `N = (19 × previous N + today's true range) / 20` reported. [Source](https://ryanoconnellfinance.com/turtle-trading-rules-and-backtests/)
- Saari sizing, stop aur adding rules N ke multiples mein likhi gayi theen, fixed dollar ya fixed % price move mein nahi. [Source](https://www.algogp.com/library/strategy-styles/turtle-trading-system)
- **Confidence:** High.

### 4.3 Jo published rules mein nahi
- RSI, MACD, moving-average crossover jaisay indicators published Turtle rules ka core hissa reported nahi hain; system jaan boojh kar simple rakha gaya — Donchian breakout + N sizing. [Source](https://forklog.com/en/how-the-turtle-strategy-is-used-in-the-crypto-market/)
- **Confidence:** Medium-high — ye published rulebook ki ghair-maujoodgi hai; Dennis ki har private trade mein koi aur tool tha ya nahi, ye **not-public** hai.

## 5. Risk qaida

- **Unit sizing:** Ek unit is size ki ke **1N move = account equity ka takreeban 1%**; formula `Unit = (1% of equity) / (N × dollars per point)`, contracts round down. [Source](https://www.algogp.com/library/strategy-styles/turtle-trading-system)
- **Stop:** Har unit ka initial stop entry se **2N** door; is sizing ke saath ek unit stop-out par takreeban **2% equity** ka loss banta hai (costs/slippage se pehle). [Source](https://synapsetrading.com/turtle-trading-rules/)
- **Pyramiding risk note:** Winner par har **½N** favourable move par ek aur unit, ek market mein zyada se zyada **4 units**; har add par puranay stops upar uthaye jatay thay taake poori position latest entry se 2N par exit ho. [Source](https://theprimetrader.com/articles/turtle-trading)
- **Zaroori arithmetic qualification:** Kuch summaries "full position max loss ≈2%" likhti hain, lekin worked example dikhata hai ke 4 units add honay ke foran baad reversal aaye to majmooi loss takreeban **5%** tak ja sakta hai (0.5% + 1% + 1.5% + 2%). Bot mein per-unit 2% ko poori stacked position ka risk samajhna ghalat hoga. [Source](https://synapsetrading.com/turtle-trading-rules/)
- **Portfolio caps:** Zyada se zyada 4 units ek market, 6 closely correlated markets, 10 loosely correlated markets, aur 12 units ek direction (long ya short) mein reported. [Source](https://www.algogp.com/library/strategy-styles/turtle-trading-system)
- **Drawdown rule:** Account har **10%** giray to notional trading capital **20%** kam karke size liya jata tha; normal size sirf recovery/new high par wapas reported. [Source](https://synapsetrading.com/turtle-trading-rules/)
- **Confidence:** High for published rules; exact live risk Dennis ne har daur mein kitni rakhi, ye **not-public** hai — aur neechay loss case dikhata hai ke apnay rules se hatnay ki shikayat bhi public record mein hai.

## 6. Entry rule

Published Turtle rules ke hisaab se (Dennis ki private live entry exact **not-public**):

1. **System 1:** Price pichlay 20-day high se upar trade karay to long, 20-day low se neechay to short; lekin agar pichla System 1 breakout winner hota to ye signal **skip** kar diya jata tha. [Source](https://synapsetrading.com/turtle-trading-rules/)
2. **System 2 (failsafe):** Price pichlay 55-day high/low se bahar jaye to entry har haal mein li jati thi, koi skip filter nahi — taake bara trend miss na ho. [Source](https://www.algogp.com/library/strategy-styles/turtle-trading-system)
3. **Timing:** Entry din ke darmiyan breakout cross hotay hi li jati thi, close ka intezaar nahi; gap se open breakout ke paar ho to open par entry reported. [Source](https://ryanoconnellfinance.com/turtle-trading-rules-and-backtests/)
4. **Adding:** Pehli unit ke baad har ½N favourable move par ek unit aur, zyada se zyada 4 units ek market mein. [Source](https://theprimetrader.com/articles/turtle-trading)
- **Confidence:** High for published rules.

## 7. Exit rule

1. **Stop-loss exit:** Price entry se 2N against jaye to exit — losers ko "each time, every time, without fail" kaatnay ka rule Faith se quoted reported hai. [Source](https://synapsetrading.com/turtle-trading-rules/)
2. **Winner exit (koi fixed profit target nahi):** System 1 long position 10-day low break par, System 2 long position 20-day low break par band; shorts ke liye ulta. [Source](https://www.algogp.com/library/strategy-styles/turtle-trading-system)
3. **Dard wala hissa:** 10/20-day exit ka intezaar aksar open profit ka bara hissa wapas de deta hai reported — ye system ki qeemat hai, bug nahi; jaldi profit lena baray winners ko kaat kar expectancy tor deta hai. [Source](https://synapsetrading.com/turtle-trading-rules/)
- **Confidence:** High for published rules; private live exit exact **not-public**.

## 8. Mashhoor case(s) — entry / exit / profit / loss

### Case A: 1974 soybean profit (reported)
- **Entry / exit prices aur dates:** **not-public** — in public sources mein exact soybean trade ki entry price, exit price ya dates nahi mileen.
- **Profit:** 1974 mein soybeans se takreeban **$500,000** profit aur 26th birthday se pehle millionaire honay ki report hai; us se pehle capital 1970 mein takreeban $3,000 aur 1973 mein $100,000 se zyada reported hai. [Source](https://whynext.co/master/richard-dennis-en.html)
- **Context:** 1970s ke inflationary, hard-trending commodity markets is method ke liye khaas tor par sazgaar thay reported — result method + market dono ka tha. [Source](https://tradingprimer.com/wisdom/richard-dennis)
- **Confidence:** Medium — number kai profiles mein reported hai, audited trade record public nahi.

### Case B: Turtle experiment 1983–88 (reported aggregate)
- **Setup:** 23 trainees, takreeban do haftay training, phir har ek ko **$250,000 se $2 million** tak Dennis ka paisa manage karne ko diya gaya reported. [Source](https://whynext.co/master/richard-dennis-en.html)
- **Profit:** Group ne takreeban paanch saal mein majmooi takreeban **$175 million** profit reported kiya. [Source](https://tradingprimer.com/wisdom/richard-dennis)
- **Zaroori qualification:** Ye $175m figure har jagah repeat hota hai lekin **audited public record nahi**; isay reported samjha jaye, confirmed nahi. [Source](https://tradingprimer.com/wisdom/richard-dennis)
- **Individual trades ki entry/exit prices, dates, per-trade profit/loss:** **not-public** — trade-by-trade record public nahi hai.
- **Confidence:** Medium for aggregate reported figure; high ke experiment aur training hui.

### Case C: 1987–88 heavy losses aur 1990 settlement (reported loss case)
- **Loss:** October 1987 crash ke aas paas takreeban **$10 million**, aur 1987–88 majmooi takreeban **$50 million** loss reported hai (ek 1997 profile net loss takreeban $60 million batata hai — sources mein farq hai, dono reported hain). [Source](https://en.wikipedia.org/wiki/Richard_Dennis)
- **Asar:** Spring 1988 mein Dennis ne outside/client money manage karna band kar diya reported. [Source](https://en.wikipedia.org/wiki/Richard_Dennis)
- **Settlement:** 1990 mein un ki firm ne investor complaints par **$2.5 million se zyada** settle kiye, baghair wrongdoing admit/deny kiye; shikayat ye thi ke unhon ne **apnay hi trading rules follow nahi kiye**. [Source](https://whynext.co/master/richard-dennis-en.html)
- **Entry/exit prices aur per-trade loss:** **not-public** in public sources found.
- **Confidence:** Medium-high — loss/settlement kai sources mein reported hai, exact total par sources mukhtalif hain ($50m vs $60m).

> **Note:** Upar section 5 ka $100,000 account / 400 shares wala hisaab ek **hypothetical worked example** hai, Dennis ki asal trade nahi — isay case ke tor par na liya jaye. [Source](https://synapsetrading.com/turtle-trading-rules/)

## 9. Sabak bot ke liye (ye hamari application hai, Dennis ka daawa nahi)

1. **Sizing entry se zyada aham hai:** Bot har market/coin mein size volatility (ATR/N) se tay karay taake har position ka dollar risk takreeban barabar ho; wild market mein size khud chhota ho jaye.
2. **Stacked risk ginna lazmi hai:** Pyramiding mein per-unit risk jama hota hai — 4 units ka majmooi stop-loss per-unit 2% nahi, worked example mein takreeban 5% tak ja sakta hai; bot total position risk par cap rakhay, sirf per-entry risk par nahi.
3. **Drawdown par size khud kam ho:** Har 10% drawdown par notional 20% kam wala rule bot mein automatic ho; losing streak mein size barhana ya revenge trading code mein mumkin hi na ho.
4. **Correlation caps:** Ek hi direction mein correlated coins par units ki hadd ho (Turtle caps: 4/6/10/12), warna ek hi move saari positions ek saath stop kar dega.
5. **Winner ko chalnay do, loser foran kaato:** Fixed chhota take-profit trend system ko tor deta hai; exit trailing channel (10/20-day type) ya 2N stop se ho, aur open profit ka kuch hissa wapas dena pehle se expected samjha jaye.
6. **Failsafe slow system:** Tez signal par filter lagay to slow (55-day type) breakout failsafe lazmi ho, warna sab se bara trend hi miss hoga — wahi trend jo saaray chhotay losses pay karta hai.
7. **Parameters puranay hain, architecture nahi:** 20/55-day exact numbers 1983 ke fit hain aur tez signal waqt ke saath decay reported hai; bot in numbers ko andha copy na karay, apnay market/timeframe par out-of-sample test karay, fees/slippage shamil karke. [Source](https://synapsetrading.com/turtle-trading-rules/)
8. **Rules likhna kaafi nahi, follow karna asal imtihan hai:** Dennis khud apnay rules se hatnay ki shikayat par settle kar chukay reported — bot mein override ka rasta hi band rakho, har signal ya to rule se jaye ya log mein wajah ke saath skip ho.
9. **Reported numbers guarantee nahi:** $175m Turtle aggregate aur $500k soybean profit audited nahi; bot ki expectation in numbers se set karna ghalat hoga.

## 10. Sources (ginti: 8)

1. Wikipedia — Richard Dennis (biography, 1987–88 losses, settlement, NYT/Time references): https://en.wikipedia.org/wiki/Richard_Dennis
2. WhyNext — Richard Dennis profile (shuruaat, soybean 1974, Turtle experiment, losses): https://whynext.co/master/richard-dennis-en.html
3. TradingPrimer — Richard Dennis and the Turtles (sizing, drawdown ladder, $175m qualification, loss figures): https://tradingprimer.com/wisdom/richard-dennis
4. AlgoGP — Turtle Trading System full rules (markets, N, unit, caps, drawdown): https://www.algogp.com/library/strategy-styles/turtle-trading-system
5. Synapse Trading — Turtle rules (Faith 2003 source, entry/exit table, worked risk example, decay): https://synapsetrading.com/turtle-trading-rules/
6. The Prime Trader — Turtle rules table (markets incl. indices, pyramiding, stops): https://theprimetrader.com/articles/turtle-trading
7. Ryan O'Connell Finance — Original rules detail (N formula, intraday entry, gap handling): https://ryanoconnellfinance.com/turtle-trading-rules-and-backtests/
8. ForkLog — Turtle strategy overview (simple system, minimal indicators, Donchian inspiration): https://forklog.com/en/how-the-turtle-strategy-is-used-in-the-crypto-market/

## 11. Overall confidence

- **High:** Naam/pehchan, futures market, mechanical trend-following strategy, published Turtle rules (Donchian 20/55 entry, 10/20 exit, N/ATR sizing, 2N stop, ½N pyramiding, portfolio caps, drawdown rule).
- **Medium:** 1974 soybean ~$500k profit, Turtle aggregate ~$175m, 1987–88 loss total ($50m vs $60m sources mukhtalif) — sab reported, audited nahi.
- **Not-public:** Har case ki exact entry/exit prices aur dates, per-trade profit/loss, Dennis ke private live parameters aur current performance.
