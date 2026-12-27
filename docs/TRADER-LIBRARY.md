# Trader Case-Study Library — Best 50 Traders

Chief hukm 2026-12-27 13:21 PKT: deep analyze karke library hub,
best traders ki entry/exit/profit/loss case studies, strategies
seekho, trade se pehle analyze karke position lo. Maqsad profit.

**Hard lines:** sirf PUBLIC sources, har case source ke saath,
jo public na mile woh `not-public` saaf likha hai, andaza kabhi
nahi. Private/stolen history ya login data kabhi nahi. Sirf
paper/shadow farzi paisa, asal order/login kabhi nahi. Library
sabak hai, jeet ka waada nahi — backtest/profit gate barqarar.

**Ginti:** kul trader 50, case source ke saath 16, not-public 34.
Machine-readable: `data/trader_library.json`. Code checklist:
`src/paper_trade_bot/trader_library.py`, cohort entry par har
qaida pass/fail signal_log aur trade record mein log hota hai.

## Mushtarka sabak checklist (code mein lazmi)

- **Trend ke saath trade, trend ke against nahi** — Ed Seykota, Richard Dennis, Paul Tudor Jones, Mark Minervini, Kristjan Kullamägi
- **Har trade ka risk pehle se tay aur chhota** — Larry Hite, Marty Schwartz, Mark Minervini, Bruce Kovner
- **Stop entry se pehle tay, sahi simt par** — Jesse Livermore, William O'Neil, Mark Minervini, Peter Brandt
- **Jeet ko daudne do — target risk se bara (RR>=1.5)** — George Soros, Stanley Druckenmiller, David Ryan, Dan Zanger
- **Haar jald kaat do, averaging down kabhi nahi** — Jesse Livermore, Paul Tudor Jones, Marty Schwartz
- **Overtrade nahi — haar ke baad revenge/flip band** — Linda Raschke, Mark Minervini, Kristjan Kullamägi
- **Volume tasdeeq ke baghair entry nahi** — William O'Neil, Dan Zanger, Kristjan Kullamägi
- **Fees/cost ka hisaab pehle — target cost se kaafi bara** — Jim Simons, Ken Griffin, Paul Rotter
- **Har trade journal mein — wajah, entry, stop, target** — Marty Schwartz, Linda Raschke, Mark Minervini

Hard fail entry block: stop ghayb/ghalat simt, RR<1.5,
risk hadd se bara, journal adhoora, trend maloom aur against,
averaging down. Baqi fail log hotay hain.

## Loss cases se sabak (kya kabhi nahi karna)

- Su Zhu/3AC, Bill Hwang, Nick Leeson: leverage + concentration
  + haar chhupana/doubling = khatma. Bot mein flip/revenge
  cooldown, coin band, profit gate isi liye hai.
- Niederhoffer, Cordier, Karen Bruton: short-vol/premium selling
  bina tail hedge ke ek din mein saalon ka munafa kha jati hai.
- Sarao: spoofing/manipulation illegal hai, hamesha mana.

## 50 Traders

### 1. Jesse Livermore — US stocks/commodities

- Strategy: Trend / line of least resistance, pivotal point, pyramid winners
- Risk: Cut losses fast; never average down
- Entry: Break through pivotal point/new high, start partial, add only in profit
- Exit: Exit on failed follow-through; sit tight while trend lasts
- Case: not-public / no verified entry-exit case — reported 1907/1929 profit figures not in contemporary documents per source
- Source: https://finabase.io/learn/articles/jesse-livermore-speculator
- Confidence: medium

### 2. Paul Tudor Jones — Global macro futures/FX

- Strategy: Discretionary macro + technical timing, 200-day MA trend filter
- Risk: Defense first; reported 5:1 reward-to-risk, cut losses aggressively
- Entry: Probe first, add as thesis confirms; right side of 200-day MA
- Exit: Cut quickly if wrong; cover when thesis done
- Case: Black Monday 1987: short index futures before 19 Oct 1987, S&P reportedly -20.5% that day; fund reportedly +125.9% in 1987, gain est. ~$100M (reported, not audited)
- Source: https://marketpedia.co/case-studies/paul-tudor-jones-1987
- Confidence: medium

### 3. George Soros — Global macro/FX

- Strategy: Reflexivity macro, flawed consensus/unsustainable peg, size by conviction
- Risk: Asymmetry first: limited downside vs large upside
- Entry: Catalyst/policy divergence makes consensus untenable
- Exit: Hold until thesis resolves/peg breaks, then cover
- Case: Black Wednesday 16 Sep 1992: reportedly short ~$10B sterling, sterling fell ~15% vs mark (reported), profit ~$1B (reported)
- Source: https://fintrev.com/finance/people/george-soros-black-wednesday
- Confidence: medium

### 4. Stanley Druckenmiller — Global macro

- Strategy: Top-down liquidity/central-bank regime, concentrate best expression
- Risk: Position sizing 70-80% of equation (reported); cut losses, press winners
- Entry: Catalyst + liquidity/price timing align, press when confirmed
- Exit: Total exit when thesis decays/policy shifts
- Case: 1992 pound trade as Quantum lead: position ~$10B, profit widely reported >$1B (estimates vary)
- Source: https://www.pensionfund.co.za/financial-planners/stanley-druckenmiller-the-investor-behind-the-30-year-record-and-what-retirees-can-learn-from-him/
- Confidence: medium

### 5. Jim Simons — Quant multi-market

- Strategy: Automated statistical models, many small edges, thousands of trades
- Risk: Diversify many small positions, cap fund size, control costs, never override model
- Entry: Model signal only
- Exit: Signal decay/reversal; retire decaying signals
- Case: not-public / no verified entry-exit case — Medallion reported ~66% p.a. before fees 1988-2018 (reported, not audited public)
- Source: https://finabase.io/learn/articles/jim-simons-and-renaissance-technologies
- Confidence: medium

### 6. Ray Dalio — Global macro/risk parity

- Strategy: Systematic macro debt-cycle models; All Weather risk balance
- Risk: Balance risk not dollars; diversify uncorrelated streams
- Entry: Model macro bets / hold all-environment assets, rebalance risk
- Exit: Systematic rebalance/model change
- Case: not-public / no verified entry-exit case — Pure Alpha reported +9.5% in 2008 (reported)
- Source: https://finabase.io/learn/articles/ray-dalio-and-bridgewater
- Confidence: medium

### 7. David Tepper — Distressed credit/equities

- Strategy: Buy bankruptcy-priced claims when backstop makes payoff asymmetric
- Risk: Downside priced in, policy caps loss vs multi-fold upside
- Entry: Cheapest capital-structure claim in panic with backstop signal
- Exit: Hold through recovery repricing
- Case: Early 2009: BAC common below $3, preferreds reported 12c/$; AIG mortgage bonds ~$1B at 9c, later ~93c Sep 2010 (reported); Appaloosa reportedly +132.7% 2009
- Source: https://holdlens.com/learn/tepper-bank-stocks-2009/
- Confidence: medium

### 8. Steve Cohen — US equities multi-strategy

- Strategy: Information edge, short-term catalyst trading, many sector teams
- Risk: Cut losses fast, central risk oversight, short holding periods
- Entry: Catalyst (earnings/deal/trial) with research edge, decide quickly
- Exit: Exit quickly when view changes
- Case: not-public / no verified entry-exit case — SAC reportedly ~30%/yr from 1992 (estimates); SAC pleaded guilty 2013, paid $1.8B, Cohen not criminally charged
- Source: https://world-live-iota.vercel.app/master/steve-cohen-en.html
- Confidence: medium

### 9. Ken Griffin — Multi-strategy/market-making

- Strategy: Independent pods, central risk book; originally convertible arbitrage
- Risk: Diversify strategies/teams, position limits, stress tests
- Entry: Team-specific; long underpriced convertible, short stock hedge
- Exit: Risk-system driven reduction on limit breach
- Case: not-public / no verified entry-exit case — Wellington reported 19.2% avg annual since 1990 (summary); flagship reported -55% 2008
- Source: https://www.fool.com/investing/how-to-invest/famous-investors/citadel/
- Confidence: medium

### 10. Ed Seykota — Futures systematic

- Strategy: Computerized trend-following EMA crossover/channel breakout, react not predict
- Risk: Reported <1% risk/trade, cap portfolio heat
- Entry: Mechanical signal in trend direction, buy next open
- Exit: Reverse crossover/trend ends/stop hit
- Case: not-public / no verified entry-exit case — client account $5,000 1972 to >250,000% by 1988 reported in Market Wizards, no third-party audit in summary
- Source: https://www.tradepiko.com/blog/ed-seykota-trading-strategy
- Confidence: medium

### 11. Richard Dennis — Liquid futures

- Strategy: Mechanical Turtle trend-following, no forecasting
- Risk: 1N move ~1% equity, 2N stop ~2%/unit, max 4 units/market
- Entry: 20-day breakout (skip if prior would win) / 55-day always; add +0.5N
- Exit: Opposite 10/20-day channel or 2N stop
- Case: not-public / no verified entry-exit case
- Source: https://openmarketjournal.com/learn/giants/richard-dennis
- Confidence: high

### 12. William Eckhardt — Broad liquid futures

- Strategy: Systematic quant trend, volatility sizing, fat tails
- Risk: Scale inversely to volatility; reduce in drawdowns
- Entry: Clean price breakout, Turtle channels
- Exit: Opposite-channel exit/2N stop
- Case: not-public / no verified entry-exit case
- Source: https://openmarketjournal.com/learn/giants/william-eckhardt
- Confidence: medium

### 13. Larry Hite — Diversified futures ~20 markets

- Strategy: Systematic trend, asymmetric bets, known worst-case loss
- Risk: Never risk >~1% equity on single trade
- Entry: Breakout signal only if predefined loss fits cap
- Exit: Preset stop; trailing exit lets winners run
- Case: not-public / no verified entry-exit case
- Source: https://openmarketjournal.com/learn/giants/larry-hite
- Confidence: medium

### 14. Michael Marcus — Commodity futures

- Strategy: Trend-following concentrated when fundamentals+technicals+tone align
- Risk: Cut losers fast/small; size only high conviction
- Entry: Price confirms view, breaks resistance; never pick bottoms
- Exit: Exit when doubtful/losing; stay with winners
- Case: not-public / no verified entry-exit case
- Source: https://kagels-trading.com/blog/michael-marcus/
- Confidence: medium

### 15. Bruce Kovner — Global macro

- Strategy: Fundamentals why, technicals when
- Risk: Stop decided first, sets size; never relax risk
- Entry: Price confirmation, breakout from tight range + macro scenario
- Exit: Exit at predefined stop if idea wrong
- Case: not-public / no verified entry-exit case
- Source: https://whynext.co/master/kovner-en.html
- Confidence: medium

### 16. Marty Schwartz — S&P futures/options/stocks

- Strategy: Short-term technical momentum, 10-day EMA red/green light
- Risk: Know exact dollar uncle point before entry; smaller after big win/loss
- Entry: Long only above/reclaim 10-day EMA; defensive below
- Exit: Cut immediately at preset loss; scaled profits into strength
- Case: not-public / no verified entry-exit case
- Source: https://openmarketjournal.com/learn/giants/marty-schwartz
- Confidence: medium

### 17. Mark Minervini — US growth stocks

- Strategy: SEPA Stage-2 uptrend + fundamentals + low-risk pivot
- Risk: Stop before buying, never widen; cap loss 10% max, small average loss
- Entry: Breakout above pivot of final tight VCP contraction, Trend Template pass
- Exit: Stop below last contraction low; raise to breakeven after R multiple; never average down
- Case: not-public / no verified entry-exit case
- Source: https://theprimetrader.com/articles/trade-like-a-stock-market-wizard-summary
- Confidence: medium

### 18. William O'Neil — US growth stocks

- Strategy: CAN SLIM earnings/new/demand/leadership/institutions/uptrend
- Risk: Cut every loss 7-8% below purchase, no exceptions
- Entry: Leader breaking out of sound base on strong volume, confirmed uptrend
- Exit: Sell -7/-8%; most profits +20-25%
- Case: not-public / no verified entry-exit case
- Source: https://uptickflow.com/en/learn/can-slim
- Confidence: high

### 19. Nicolas Darvas — US stocks

- Strategy: Darvas Box: new-high stocks breaking tight boxes on rising volume
- Risk: Stop below box bottom, raise below each higher box, never lower
- Entry: Confirmed box, buy-stop above box top on volume expansion
- Exit: Sell below current box bottom/trailing stop
- Case: not-public / no verified entry-exit case
- Source: https://www.thecorporatetrader.com/famous-strategies/darvas-box-theory
- Confidence: high

### 20. Dan Zanger — US leading growth stocks

- Strategy: Chart-pattern breakouts + rapid earnings/sales + volume
- Risk: Exit quickly below breakout; never chase >5% above pivot
- Entry: Over pattern trendline/pivot with volume above trend
- Exit: Sell failed breakouts immediately; partial 15-20% rise, hold strongest
- Case: not-public / no verified entry-exit case
- Source: https://www.newtraderu.com/2021/04/15/dan-zanger-ten-trading-rules/
- Confidence: medium

### 21. Kristjan Kullamägi — US momentum stocks/crypto

- Strategy: Momentum stair-step breakouts, Episodic Pivots, parabolic shorts, 10/20 SMA
- Risk: Risk 0.25-1.0% equity/trade; position 10-20%, max 25-30% overnight
- Entry: Opening-range high breakout of tight consolidation after +30-100% move, or >=10% catalyst gap
- Exit: Hard stop low of day max 1 ATR; sell 1/3-1/2 after 3-5 days, breakeven, trail 10/20 SMA
- Case: not-public / no verified entry-exit case
- Source: https://tradingplaybooks.com/traders/qullamaggie
- Confidence: medium

### 22. David Ryan — US growth stocks

- Strategy: CAN SLIM earnings/relative strength, breakout timing
- Risk: Max ~7% loss/position; start ~5% capital, pyramid winners, never average down
- Entry: Breakout from proper base near pivot on strong volume; pullback 21/50 MA
- Exit: Cut failed breakouts quickly; sell into strength 20-25% zone (summary)
- Case: not-public / no verified entry-exit case — reported ~1,379% compounded 1985-1987, no single trade
- Source: https://www.ebc.com/forex/david-ryan-strategy-1379-three-year-run
- Confidence: medium

### 23. Linda Raschke — Futures/options short-term

- Strategy: Street Smarts setups: Holy Grail pullback, Turtle Soup reversal
- Risk: Defined initial risk point; scale out, exit if fails, no averaging down
- Entry: Holy Grail: ADX14>30 rising, pullback 20 EMA, buy stop above prior high
- Exit: Stop new swing low, tighten advancing; objective prior swing high
- Case: not-public / no verified entry-exit case
- Source: https://openmarketjournal.com/learn/giants/linda-raschke
- Confidence: medium

### 24. Larry Williams — Futures

- Strategy: Mechanical systematic: COT, seasonality, Williams %R, volatility breakout
- Risk: No more than 2-3% account/trade, at least 2-3 confirming factors (source)
- Entry: Multiple factors align: COT/seasonality/%R/volatility breakout
- Exit: %R/system exit; reduced size near year-end 1987 to protect gains
- Case: 1987 World Cup: $10,000 to $1,147,607 (11,376% net, organizer-reported), peaked >$2.1M mid-year; complete trade series not public
- Source: https://www.edgepedia.org/larry-r-williams
- Confidence: medium

### 25. Al Brooks — E-mini S&P 5m price action

- Strategy: Bar-by-bar price action, 20 EMA; trend with trend, range buy low sell high
- Risk: Trader's Equation positive; reward>=risk; never double up after losses
- Entry: H2/L2 second pullback to 20 EMA; buy stop above signal bar
- Exit: Scalp 1-1.5x risk, swing measured move 2-4x; partial + breakeven
- Case: not-public / no verified entry-exit case
- Source: https://www.onetrend.app/books/en/al-brooks-price-action-summary.html
- Confidence: medium

### 26. Bill Lipschutz — FX G10/options

- Strategy: Discretionary macro FX scenarios via options, price-action check
- Risk: Define max loss before entry, ~3:1 ideal, avoid correlated concentration, cut size losing streak
- Entry: Start small, add as market confirms scenario
- Exit: Lighten as fundamentals/price change; exit if premise lost
- Case: not-public / no verified entry-exit case — reported >$300M/yr for Salomon mid-1980s, no single trade
- Source: https://openmarketjournal.com/learn/giants/bill-lipschutz
- Confidence: medium

### 27. Andrew Krieger — FX options

- Strategy: Aggressive currency options on vulnerable currency after crash
- Risk: FAILURE-LESSON scale: reported $700M limit, up to 400:1 options leverage — bot mein mana
- Entry: Short NZD via put options late Oct 1987 after Black Monday
- Exit: Cover after NZD fell ~5% in hours (reported)
- Case: Kiwi trade 1987: short NZD, NZD fell ~5% in hours, Bankers Trust profit ~$300M reported (press/own account, not bank records); bonus ~$3M reported
- Source: https://www.investopedia.com/articles/forex/100515/these-are-most-famous-forex-traders-ever.asp
- Confidence: medium

### 28. Peter Brandt — Global futures/FX/crypto charts

- Strategy: Classical charting rectangles/triangles/head-shoulders, weekly to daily
- Risk: Planned loss small % capital, size back from stop; 0.6-1% cited
- Entry: Decisive breakout through pattern boundary, buy-stop threshold
- Exit: Stop at pattern invalidation; breakeven ~1 week; partial at measured objective
- Case: not-public / no verified entry-exit case
- Source: https://openmarketjournal.com/learn/giants/peter-brandt
- Confidence: medium

### 29. Arthur Hayes — Crypto macro

- Strategy: Macro liquidity thesis: dollar liquidity expansion = long crypto
- Risk: Directional book 5-10% of assets (interview summary)
- Entry: Add risk when dollar liquidity expands; no mechanical price entry in source
- Exit: Reduce when liquidity thesis changes; no mechanical exit in source
- Case: not-public / no verified entry-exit case — interview summary claims 140% return that year on directional book, no trade entry/exit
- Source: https://www.odaily.news/en/post/5214603
- Confidence: medium

### 30. GCR (Gigantic Rebirth) — Crypto perps/altcoins

- Strategy: Contrarian/reflexivity: fade crowded euphoric narratives, unlocks/distribution
- Risk: Small exposure, predefined stop, avoid high leverage (secondary summary)
- Entry: Sentiment/leverage extremes + structural sellers, position opposite crowd
- Exit: Close if narrative backed by real fundamentals/flows
- Case: Partial: Mar 2022 $10M wager LUNA below $92.40 within a year escrowed via Cobie + reported additional $10M short; settlement profit not in source
- Source: https://www.htx.com.hr/feed/community/22622467?comment=1
- Confidence: low

### 31. Hsaka — Crypto perps

- Strategy: Short-term price-action/market-structure, leverage/crowding/funding/liquidations
- Risk: No reliable public size/stop record; small positions, pre-set exits for style
- Entry: Key highs/lows break and hold (themes only, no formal rulebook)
- Exit: Not published formal rulebook
- Case: not-public / no verified entry-exit case
- Source: https://world-live-iota.vercel.app/master/hsaka-en.html
- Confidence: low

### 32. Cobie (Jordan Fish) — Crypto tokens/launches

- Strategy: Fundamentals/valuation: mcap vs FDV, unlocks, float, incentives
- Risk: Track unlocks/float; beware low-float high-valuation launches
- Entry: Don't chase overpriced launches; wait better entry or sit out
- Exit: Not publicly documented
- Case: not-public / no verified entry-exit case
- Source: https://world-live-iota.vercel.app/master/cobie-en.html
- Confidence: low

### 33. Andrew Kang — Crypto venture/tokens

- Strategy: Early S-class teams, accumulate ownership, contrarian macro timing
- Risk: Accumulate after 5-10x if conviction high (own post); no fixed stop stated
- Entry: Early teams excellent product, accumulate before liquidity scale
- Exit: Sell when market overheats (no precise trigger)
- Case: not-public / no verified entry-exit case — own post claims $50k 2018 portfolio grew to fund-comparable by mid-2021, no verified single trade
- Source: https://www.bitget.com/news/detail/12560603906924
- Confidence: medium

### 34. Mike Novogratz — Macro/crypto Galaxy Digital

- Strategy: Top-down macro, Bitcoin digital store of value, institutional adoption
- Risk: Recommended 2-5% crypto allocation retail; thirds BTC/ETH/venture (reported)
- Entry: Accumulate early institutional thesis; named levels/ranges public
- Exit: No mechanical exit in source
- Case: not-public / no verified entry-exit case — reported made $250M crypto 2016-2017; 20% net worth BTC/ETH by 2017 (reported)
- Source: https://seedlist.com/investors/mike-novogratz
- Confidence: medium

### 35. Dan Morehead — Crypto Pantera Capital

- Strategy: Blockchain venture + liquid tokens, macro background
- Risk: Diversified funds; concentrated SOL position reported 2025
- Entry: Early institutional vehicle; bought BTC ~$65 in 2013 launch
- Exit: Long-term hold/venture exits; no single-trade rule in source
- Case: Pantera Bitcoin Fund launched 2013 BTC ~$65, rose >$1,000 by year-end (reported); lifetime return reported 131,165% net fees late 2024 — fund-level, not single trade exit
- Source: https://seedlist.com/investors/dan-morehead
- Confidence: medium

### 36. Kyle Samani — Crypto venture/liquid

- Strategy: Thesis-driven: open finance/Web3, market structure/network effects
- Risk: Concentrated high-conviction bets, not broad diversification
- Entry: Thesis+market structure+network effects align; doubled Solana
- Exit: Not stated in source
- Case: not-public / no verified entry-exit case — Multicoin led Solana seed Mar 2018 at $0.04/SOL per source, no exit/profit given
- Source: https://en.theblockbeats.news/news/27380
- Confidence: medium

### 37. Ari Paul — Crypto hedge fund/derivatives

- Strategy: Probability-weighted risk-sized exposure, asymmetric upside
- Risk: Size by position: e.g. 1% BTC vs half savings; avoid uncompensated risk
- Entry: Size so expected return/risk favorable; sometimes flat is best
- Exit: Probability-weighted rebalance/flat; no fixed rule in source
- Case: Reported Dec 2017 $1M BTC options position expiring 28 Dec 2018, described almost guaranteed total loss; Paul confirmed to CNBC as risk management; final P/L not verified
- Source: https://news.bitcoin.com/1-million-btc-options-position-set-to-expire-on-dec-28/
- Confidence: medium

### 38. Willy Woo — Bitcoin on-chain

- Strategy: NVT ratio valuation (mcap/on-chain volume), crypto P/E
- Risk: High NVT ~70+ overvaluation risk; low ~30-50 accumulation zone (indicator)
- Entry: Low NVT vs usage = undervaluation signal (analytical)
- Exit: High NVT = price outpaced utility (analytical)
- Case: not-public / no verified entry-exit case
- Source: https://www.spark.money/glossary/nvt-ratio
- Confidence: medium

### 39. Raoul Pal — Global macro/crypto

- Strategy: Liquidity-first macro: global liquidity/debt cycle drives crypto/tech
- Risk: Size for volatility; beginner rules: no leverage, quality tokens, avoid FOMO
- Entry: Accumulate when liquidity supports risk assets; avoid FOMO chase
- Exit: Cycle risk overlay; no precise trigger in source
- Case: not-public / no verified entry-exit case
- Source: https://www.institutionalinvestor.com/article/why-raoul-pal-went-all-crypto-and-where-he-sees-it-going-next
- Confidence: high

### 40. Su Zhu — Crypto hedge fund 3AC (loss case)

- Strategy: High-conviction leveraged concentrated crypto bets, borrowed billions
- Risk: RISK FAILURE: leverage + concentration + no risk framework (MAS finding reported)
- Entry: Concentrated long LUNA/GBTC/stETH with borrowed money
- Exit: Forced liquidation 27 Jun 2022 BVI court order
- Case: 3AC collapse: ~$200M Luna position Feb 2022 rendered near worthless May 2022; creditor claims $3.5B; losses >$4.2B 2021-2022 reported
- Source: https://en.wikipedia.org/wiki/Three_Arrows_Capital
- Confidence: high

### 41. Tom Sosnoff — Listed options

- Strategy: Sell short strangles OTM puts/calls, IV mean reversion
- Risk: Liquid underlyings, control size, avoid IV Rank <30
- Entry: IV Rank >50 preferred, ~20 delta, ~45 DTE
- Exit: Close <=50% max profit; manage/roll near 21 DTE
- Case: not-public / no verified entry-exit case
- Source: https://www.thetaprofits.com/tom-sosnoffs-favorite-options-strategy-why-he-embraces-unlimited-risk/
- Confidence: medium

### 42. Victor Niederhoffer — S&P options/Thai (loss case)

- Strategy: Statistical contrarian, selling OTM S&P puts
- Risk: RISK FAILURE: excessive leverage short-vol; bigger put sales to recover Thai loss
- Entry: Sold ~20,000 S&P put contracts ~$4.15B notional (source)
- Exit: Forced covering/liquidation margin calls 27 Oct 1997 fall
- Case: Puts sold $4-6, low $0.60, rose to $16; nearly $100M client capital lost one day reported, after ~$50M Thai loss
- Source: https://app.porterandcompany.com/article/the-dark-side-of-options-trading
- Confidence: medium

### 43. Nick Leeson — Nikkei futures/options (loss case)

- Strategy: Unauthorized directional futures/options, hidden error account 88888
- Risk: RISK FAILURE: no stop, doubling to recover, hid losses, front+back office same person
- Entry: Short straddle 16 Jan 1995 betting stability overnight (source)
- Exit: Forced collapse; fled 23 Feb 1995, Barings bankrupt 26 Feb 1995
- Case: Losses £827M (~$1.4B) reported, twice Barings trading capital; Kobe earthquake 17 Jan 1995 crashed Nikkei against position
- Source: https://www.investopedia.com/ask/answers/08/nick-leeson-barings-bank.asp
- Confidence: high

### 44. Julian Robertson — Long/short equity Tiger

- Strategy: Long best stocks, short worst, deep fundamental research
- Risk: Price must match value; close fund rather than chase bubble
- Entry: Well-run companies sensible price long; weakening/expensive short
- Exit: Exit/close when market not understood; returned capital 30 Mar 2000
- Case: not-public / no verified entry-exit case — Tiger $8M 1980 to $22B peak, reported 31.7%/yr 18 years after fees (summary)
- Source: https://www.investopedia.com/terms/j/julian-robertson.asp
- Confidence: medium

### 45. Bill Hwang — US equities swaps Archegos (loss case)

- Strategy: Concentrated leveraged longs via total-return swaps
- Risk: RISK FAILURE: hidden concentration/leverage, no bank saw full exposure
- Entry: Large economic long via swaps not direct shares
- Exit: Banks liquidated after margin default 26 Mar 2021
- Case: ViacomCBS -27% 26 Mar 2021 in liquidations; Hwang loss est. $8B/10 days WSJ or $20B/2 days Bloomberg (conflicting reported)
- Source: https://en.wikipedia.org/wiki/Archegos_Capital_Management
- Confidence: medium

### 46. James Cordier — Options premium selling (loss case)

- Strategy: Theta/premium selling
- Risk: RISK FAILURE: concentration, inadequate hedging, sizing on historical vol (source grouping)
- Entry: Not documented in retrieved source
- Exit: Not documented in retrieved source
- Case: Source describes $150M collapse and Catastrophic Loss Event email to 290 clients; no verified individual entry/exit
- Source: https://www.navnoorbawaresearch.com/p/how-hedge-funds-monetise-options
- Confidence: low

### 47. Karen Bruton — Index options (loss case)

- Strategy: Sell index strangles OTM puts/calls
- Risk: RISK FAILURE: rolling to defer realized losses (SEC allegations summary)
- Entry: Sell OTM index puts+calls short strangle
- Exit: Roll losers, month-end gain realization pushing losses later (alleged)
- Case: SEC alleged >$50M unrealized losses; settled Sep 2018 no admission, $1.24M disgorgement + $250k penalty
- Source: https://www.backtoast.com/famous-put-sellers
- Confidence: medium

### 48. Navinder Singh Sarao — CME E-mini S&P (illegal case)

- Strategy: Illegal spoofing/dynamic layering — MANA hai, sirf warning case
- Risk: RISK/LEGAL FAILURE: manipulation, permanent bans
- Entry: 4-6 huge sell orders away from ask (admitted conduct)
- Exit: Cancel spoof orders before execution
- Case: Admitted artificial imbalance incl 6 May 2010 Flash Crash; >$38M sanctions incl $12,871,587.26 disgorgement (court/CFTC source)
- Source: http://business.cch.com/srd/pr7486-16-11182016.pdf
- Confidence: high

### 49. Paul Rotter — Eurex Bund futures scalping

- Strategy: Very-short-term order-book scalping/market-making
- Risk: Scale back losing, aggressive winning (source)
- Entry: Large order one side, others join, cancel and reverse as price approaches
- Exit: Scalp next 3-5 ticks
- Case: not-public / no verified entry-exit case
- Source: https://www.earn2trade.com/blog/paul-rotter/
- Confidence: medium

### 50. Tom Baldwin — CBOT T-bond futures pit

- Strategy: Pit scalping, tape/order-flow/crowd behavior
- Risk: Scalping keeps mistakes small; wait when uncertain
- Entry: Contrarian when crowd overconfident/price fails react to news
- Exit: Wait favorable exit after decision; pyramid only profitable
- Case: not-public / no verified entry-exit case
- Source: https://en.forexclub.pl/Tom-Baldwin--the-man-who-could-move-the-bond-market/
- Confidence: low

## Collector merge — 60 agents, 60 files (2026-12-27)

Collector ginti 60 (har trader par alag agent, batchon mein), files 60 `docs/trader-cases/`, kul traders 60 (hadaf 50-100 ke andar), case source wali files 58, personal case not-public 2 (Al Brooks, Tom Sosnoff), source links kul 712. Sirf public data.

### 16 verified common strategies — default

1. trend ke saath
2. breakout confirmation
3. pullback entry
4. relative strength/momentum
5. volume tasdeeq
6. ATR position sizing
7. risk cap chhota
8. stop entry se pehle
9. jeet daudne do RR>=1.5
10. haar jald kaato
11. averaging down mana
12. diversification/correlation cap
13. regime filter
14. cost/fees gate
15. journal lazmi
16. drawdown par size kam/profit gate

Paper currency: **1000 se 10000 farzi**, purani ginti alag rakhi jayegi. Jeet waada nahi, profit/backtest gate barqarar.

### Case files index

- Jesse Livermore: `docs/trader-cases/jesse-livermore.md` sources 12
- Paul Tudor Jones: `docs/trader-cases/paul-tudor-jones.md` sources 9
- George Soros: `docs/trader-cases/george-soros.md` sources 14
- Stanley Druckenmiller: `docs/trader-cases/stanley-druckenmiller.md` sources 14
- Jim Simons: `docs/trader-cases/jim-simons.md` sources 15
- Ray Dalio: `docs/trader-cases/ray-dalio.md` sources 8
- David Tepper: `docs/trader-cases/david-tepper.md` sources 15
- Steve Cohen: `docs/trader-cases/steve-cohen.md` sources 9
- Ken Griffin: `docs/trader-cases/ken-griffin.md` sources 11
- Ed Seykota: `docs/trader-cases/ed-seykota.md` sources 11
- Richard Dennis: `docs/trader-cases/richard-dennis.md` sources 8
- William Eckhardt: `docs/trader-cases/william-eckhardt.md` sources 9
- Larry Hite: `docs/trader-cases/larry-hite.md` sources 17
- Michael Marcus: `docs/trader-cases/michael-marcus.md` sources 10
- Bruce Kovner: `docs/trader-cases/bruce-kovner.md` sources 9
- Marty Schwartz: `docs/trader-cases/marty-schwartz.md` sources 8
- Mark Minervini: `docs/trader-cases/mark-minervini.md` sources 7
- William O'Neil: `docs/trader-cases/william-o-neil.md` sources 9
- Nicolas Darvas: `docs/trader-cases/nicolas-darvas.md` sources 14
- Dan Zanger: `docs/trader-cases/dan-zanger.md` sources 12
- Kristjan Kullamägi: `docs/trader-cases/kristjan-kullamagi.md` sources 8
- David Ryan: `docs/trader-cases/david-ryan.md` sources 10
- Linda Raschke: `docs/trader-cases/linda-raschke.md` sources 23
- Larry Williams: `docs/trader-cases/larry-williams.md` sources 19
- Al Brooks: `docs/trader-cases/al-brooks.md` sources 14
- Bill Lipschutz: `docs/trader-cases/bill-lipschutz.md` sources 11
- Andrew Krieger: `docs/trader-cases/andrew-krieger.md` sources 8
- Peter Brandt: `docs/trader-cases/peter-brandt.md` sources 10
- Arthur Hayes: `docs/trader-cases/arthur-hayes.md` sources 18
- GCR (Gigantic Rebirth): `docs/trader-cases/gcr-gigantic-rebirth.md` sources 8
- Hsaka: `docs/trader-cases/hsaka.md` sources 11
- Cobie (Jordan Fish): `docs/trader-cases/cobie-jordan-fish.md` sources 22
- Andrew Kang: `docs/trader-cases/andrew-kang.md` sources 11
- Mike Novogratz: `docs/trader-cases/mike-novogratz.md` sources 16
- Dan Morehead: `docs/trader-cases/dan-morehead.md` sources 17
- Kyle Samani: `docs/trader-cases/kyle-samani.md` sources 16
- Ari Paul: `docs/trader-cases/ari-paul.md` sources 15
- Willy Woo: `docs/trader-cases/willy-woo.md` sources 15
- Raoul Pal: `docs/trader-cases/raoul-pal.md` sources 12
- Su Zhu: `docs/trader-cases/su-zhu.md` sources 14
- Tom Sosnoff: `docs/trader-cases/tom-sosnoff.md` sources 13
- Victor Niederhoffer: `docs/trader-cases/victor-niederhoffer.md` sources 10
- Nick Leeson: `docs/trader-cases/nick-leeson.md` sources 5
- Julian Robertson: `docs/trader-cases/julian-robertson.md` sources 10
- Bill Hwang: `docs/trader-cases/bill-hwang.md` sources 15
- James Cordier: `docs/trader-cases/james-cordier.md` sources 7
- Karen Bruton: `docs/trader-cases/karen-bruton.md` sources 8
- Navinder Singh Sarao: `docs/trader-cases/navinder-singh-sarao.md` sources 7
- Paul Rotter: `docs/trader-cases/paul-rotter.md` sources 5
- Tom Baldwin: `docs/trader-cases/tom-baldwin.md` sources 7
- John Paulson: `docs/trader-cases/john-paulson.md` sources 12
- Michael Burry: `docs/trader-cases/michael-burry.md` sources 16
- David Einhorn: `docs/trader-cases/david-einhorn.md` sources 20
- Blair Hull: `docs/trader-cases/blair-hull.md` sources 9
- Toby Crabel: `docs/trader-cases/toby-crabel.md` sources 12
- Jeff Yass: `docs/trader-cases/jeff-yass.md` sources 10
- David Shaw: `docs/trader-cases/david-shaw.md` sources 15
- Cliff Asness: `docs/trader-cases/cliff-asness.md` sources 13
- Israel Englander: `docs/trader-cases/israel-englander.md` sources 9
- Boaz Weinstein: `docs/trader-cases/boaz-weinstein.md` sources 10
