# Dream Strategy — 10 Dollar se 100 Dollar (Shadow Challenge)

Chief ka hadaf (2026-12-24 18:29 PKT): Muse, Gemini agents, ChatGPT, Claude aur DeepSeek mil kar ek trading agent train karein jo **10 dollar se 100 dollar** bana sakay, har ghantay multiple coins dekhay samjhay, aisi dream strategy banaye jo ab tak kisi ne na banayi ho.

**Khuli warning pehle:** $10→$100 (10x) aur 80/20 dono baray hadaf hain, **zamanat koi nahi**. Win rate se zyada **positive expectancy** ahem hai. Claude ki warning bhi record hai: **80% win ratio fees ke baad bhi nuqsan de sakta hai** — asal paimana fees ke baad ausat munafa per trade hai. Us ka andaza: 0.4% ausat munafa per trade par 10 guna ke liye takreeban **575 trades**. Har ghantay zabardasti trade (mahinay takreeban 720 trades) fees/spread/slippage se $10 kha jayegi — is liye **scan har ghantay, trade sirf quality setup par**. 80% win + chhota target ek jaal hai: bari haar chhoti jeeton ko kha sakti hai.

**Usool (ChatGPT Blueprint):** **Profit se pehle Survival, Survival ke baad Consistency.**

**Sakht hadd:** yeh engine **SHADOW/CHALLENGE mode** mein hai — alag farzi **10 USDT** ledger (`data/challenge_10_to_100.json`). Live paper account (1,000 USDT, 8-point checklist, risk 0.5%) ko haath nahi lagta aur qawaid pehli 30 band trades tak nahi badaltay. Challenge risk 2% **sirf shadow hisaab** mein hai, live mein nahi. Asal paisa/exchange login kabhi nahi jab tak Chief khud real ka hukm na dein. Leverage nahi.

## Panchon rehnumaon ka mila hua engine

1. **Gemini Agent 1 (Neon)** — chat "Chief Ka Trading Bot Plan" (https://gemini.google.com/app/951d246d283cc4ba): **Regime-Adaptive Confluence Engine** — pehle market regime (trending/ranging/choppy), har ghantay har coin ko 100 mein se score, sirf 80+ par trade, 4 indicator layer, self-learning weights.
2. **Gemini Agent 2** — chat "Trading Bot Plan" (https://gemini.google.com/app/76253e9782d8fb9b; Neon high demand ki wajah se jawab **Helium High** model se aaya, yeh record yahan rakha hai): **RAMS** — regime gatekeeper, liquidity-sweep trap entry, cross-coin relative strength, sakht risk aur asal paisay se pehle ki sharaait.
3. **Gemini Agent 2 profile (Neon)** — chat "Chief Ka Trading Bot Plan" (https://gemini.google.com/app/951d246d283cc4ba): 3 regime strategies — **Rubber-Band Engine, Shadow Sniper, Coiled Spring** — shadow signals ke tor par.
4. **Gemini Agent 3 (Risk Critic, Neon)** — chat "Risk Critic Validation" (https://gemini.google.com/app/aa90e233353f27c5): red-team sakht qawaid — friction gate, correlated cap, kill-switch, proof lock.
5. **ChatGPT (teesra rehnuma, Free plan)** — chat "Trading Strategy Plan" (https://chatgpt.com/c/6b2d1f58-f1ec-83e8-98e1-9f9ce77461ea): **"Chief's Dream Strategy — Blueprint V1.0"** Hybrid Multi-Coin Adaptive Strategy — Market Agreement Score weights, OBV/MACD/Volume Profile, Cross-Coin Relative Strength Rotation, rozana 1.5% sakht hadd. **v0.5.0 mein is ka behtreen hissa mila diya gaya hai.**
6. **Claude (chautha rehnuma, Free plan)** — chat "Dream trading strategy plan" (https://claude.ai/chat/c4a7b411-7596-3a23-9362-d08d4c85a401): bunyad **"market healthy, strong coin, entry on a dip"** — 4h market filter, Healthy Dip entry, sakht risk haddain, aur sab se ahem **incomplete candle/lookahead jaanch** jo 80% win jhoota dikha sakta hai. **v0.6.0 mein is ka behtreen hissa mila diya gaya hai.**
7. **DeepSeek (panchwan rehnuma)** — chat "Trading Bot Plan" (https://chat.deepseek.com/a/chat/s/175735d6-f738-4d33-9f5e-25e4fbab7b7d): **GHOST-LADDER** — sirf ranging/consolidation regime mein wick sweep, trending mein bot bahar; partial exit ladder; coin tiers; universe scan. Nazariya: **$10→$100 prediction se nahi, survival aur compounding se aata hai; asal paimana account kitne din zinda rehta hai.** **v0.7.0 mein is ka behtreen hissa mila diya gaya hai.**

**Rehnuma tartib (Chief):** Gemini dono agents zyada credit, har ghantay report; ChatGPT/Claude/DeepSeek normal account, hisaab walay doraniye par rozana **95% limit istemal, 5% bachi** rahe.

## Ikhtilaf aur sakht wala faisla

| Masla | Agent 1 | Agent 2 / 3 | Liya gaya (sakht wala) |
|---|---|---|---|
| Confidence filter | 80+ score | 75+ (Agent 2) | **80+** |
| Challenge risk | 2–3% | 1–2% (Agent 2) | **2% default** (darmiyani sakht, sirf shadow) |
| Rozana nuqsan hadd | 10% ($1) | 5% (Agent 2), 2% (Agent 3), **1.5% (ChatGPT)** | **1.5% sakht wala**, phir rukna |
| Cooldown | 2 haar par 2 ghantay | 3 haar par 6 ghantay (Agent 2) | **dono** |
| Time-stop | — | 4 ghantay challenge (Agent 2) | **4 ghantay challenge shadow**; live paper 7 din barqarar |
| Profit factor gate | — | 1.5 (Agent 2), 1.35 (Agent 3) | **1.5 sakht wala** |
| Paper trades gate | — | 200–300 (Agent 2), 100–150 (Agent 3 proof lock), 100–200 simulated (ChatGPT) | proof lock **100–150**, asal paisay se pehle **200–300** wali sakht shart barqarar |
| Risk per trade | 2–3% challenge | 1–2% (Agent 2), **0.5% (ChatGPT)** | live **0.5%** barqarar; challenge shadow **2%** sirf hisaab mein |
| Coins | core + scout SUI/DOGE/NEAR | BTC, ETH, SOL, BNB, XRP, LINK, DOGE, AVAX (ChatGPT) | scout **SUI/NEAR izafa barqarar** (volume 2 guna shart ke saath) |
| Khuli positions | 1 challenge | zyada se zyada 2 (ChatGPT), 1 trade takreeban $5 (Claude) | challenge **1**, position balance ka zyada se zyada **50%** (10 par takreeban 5 USDT), live note **zyada se zyada 2** |
| Time-stop (Claude) | — | 24 ghantay (Claude) | challenge sakht **4 ghantay barqarar** |
| Haar ke baad | 2 haar/2 ghantay, 3 haar/6 ghantay | **2 haar ke baad din band** (Claude) | **din band sakht wala**; 3 haar par kam az kam 6 ghantay bhi |
| Stop ki hadd | ATR stop | stop 3.5% se door ho to skip (Claude) | **3.5% hadd code mein** |
| Balance halt | drawdown 12% halt | balance $8 par ruk kar jaanch (Claude) | **dono** — 12% drawdown (10 se 8.8) pehle aata hai, 8 USDT halt bhi hai |
| Profit factor (Claude) | — | 1.3 se oopar (Claude) | sakht **1.5 barqarar** |
| Max drawdown (Claude) | — | 15% se kam (Claude) | sakht **12% barqarar** |
| Rozana hadd (DeepSeek) | 1.5% (ChatGPT) | $1 yani 10%, phir 24 ghantay band (DeepSeek) | sakht **1.5% barqarar** |
| Kill switch (DeepSeek) | balance $8 halt (Claude) | $7 se neechay kill + Chief alert (DeepSeek) | sakht **$8 barqarar** |
| Challenge risk (DeepSeek) | 2% shadow | 1% ($0.10) (DeepSeek) | **2% shadow barqarar**, ikhtilaf note hai |
| Indicators (DeepSeek) | RSI/MACD score mein hain | sirf chaar: ATR, ADX+EMA slope, VWAP/volume profile, order-flow proxy; RSI/MACD lagging, jaan boojh kar nahi | RSI/MACD **abhi nahi hataye** — saboot shadow se aayega; order-flow proxy score/log mein shamil |
| Exit (DeepSeek) | single target | partial ladder 50% 1R, 30% 2R, 20% trailing | **ladder default on**, config se band ho sakta hai; fees har hisay par |

## Engine kaisay chalta hai (`src/paper_trade_bot/dream.py`)

- **Coins pool aur tiers (DeepSeek):** **Tier 1 BTC/ETH** regime tasdeeq/macro compass; **Tier 2 SOL, BNB, XRP, LINK** core (AVAX maujooda core barqarar); **Tier 3 ARB, OP, INJ** scout **aadha size, zyada se zyada ek**; momentum scout **SUI, DOGE, NEAR** barqarar, sirf jab volume aam se **2 guna** ho. Tier label config/score/log mein hai. Low-cap meme/hype **blacklist** config mein hai (PEPE, SHIB, FLOKI, BONK, WIF); nayi listing/low-cap/**high-funding** se bacho — scout ka funding rate public data se jaancha jata hai, hadd (0.05%) se zyada ho to scout skip, data na milay to "data nahi" log, andaza nahi.
- **Universe scan (DeepSeek):** har dream-scan mein MEXC public 24hr tickers se takreeban **60 zyada volume walay USDT coins** ki fehrist log hoti hai aur **2–3 candidate** chunay jatay hain (musbat lekin hadd se zyada garam nahi 24h harkat; stablecoin/leveraged token/blacklist candidate nahi). Score sirf maujooda watchlist par hota hai, candidate sirf observation hai, auto trade nahi. API fail ho to saaf log, andaza nahi.
- **Data:** MEXC public klines **1H + 15m + 4h + 5m** (bina login/key), source+waqt record.
- **LOOKAHEAD JAANCH (Claude, v0.6.0):** tamam scan/signal/backtest sirf **BAND (closed) candles** istemal kartay hain. Exchange fetch par chalti hui **incomplete candle gira di jati hai** (`data.py` `closed_candles`: band honay ka waqt close_time ya open_time+interval se naapa jata hai) aur girayi gayi ginti print hoti hai. Incomplete candle ka high/low/close dekh kar faisla karna jhoota 80% win dikha sakta hai — test sabit karta hai ke extreme incomplete candle score/signal nahi badalti. Backtest mein faisla band candle ke close par, entry aglay open par hota hai. CSV historical data band candles samjha jata hai. Funding rate / order-book imbalance sirf public data milay to log hota hai, warna **"data nahi" saaf log**, andaza nahi. Open interest ka tasdeeq-shuda public source tay nahi, is liye woh bhi "data nahi" log hota hai.
- **Regime gatekeeper:** trending mein pullback/breakout-retest, sideways (ranging) mein mean-reversion/liquidity sweep, **choppy/khabar/kam liquidity mein no-trade**. Regime ADX + EMA slope + ATR% se pehchana jata hai.
- **Market Agreement Score 100 mein se, 5 hisay** (ChatGPT Blueprint weights, config mein, har hissa alag print/log): **trend 25** (EMA 20/50/200 1H+15m, ADX), **momentum 20** (VWAP, RSI 14, MACD histogram), **volume 20** (relative volume spike kam az kam 1.5 guna, OBV simt, volume delta andaza), **structure 20** (pichlay 24h high-low zone, HH/HL structure, volume profile POC andaza, BTC ke muqablay relative strength), **volatility 15** (ATR hadd).
- **Volume Profile andaza:** aakhri 72 candles ki typical price (H+L+C)/3 ko 12 qeemat khano mein rakh kar har khane mein candle ka volume jama hota hai; sab se zyada volume wala khana POC andaza hai aur value area woh hissa hai jismein 70% volume aa jaye. Yeh candle data se bana **andaza** hai, exchange ka asal tick profile nahi — code/docs mein "estimate" saaf likha hai.
- **Cross-Coin Relative Strength Rotation:** har dream-scan mein tamam coins BTC ke muqablay 24h relative strength se rank hotay hain aur top rotation umeedwar print/log hota hai. Ranking sirf observation hai, akeli buy signal nahi.
- **80+ score sirf high-priority observation hai, auto buy nahi** — shadow trade tab bhi tamam gates (friction, regime, macro, circuit breaker, kill-switch) pass honay par hoti hai; warna koi trade nahi.
- **ATR dynamic stop/target:** stop 1.5×ATR, target kam az kam 1:1.5 risk-reward.
- **Friction gate (Agent 3):** expected target round-trip cost (fees+slippage, kul 0.30%) ka kam az kam **5 guna** ho, **aur** friction **0.20R se zyada ho to reject** — stop itna tight na ho ke fees hi edge kha jayen. Pehlay asal scan (2026-12-24 18:33 PKT) mein XRP 80 score par bhi friction 0.27R ki wajah se reject hua — yehi sakhti asal hai.
- **Self-learning weights:** har band shadow trade ke baad layer weights ka log aur hadd ke andar chhoti tabdeeli (`data/dream_weights.json`), sirf shadow score mein, wajah ke saath. **Overfitting warning:** chhoti ginti par weights badalna khud ko dhoka hai; live qawaid is se kabhi nahi badaltay.

## Panch regime strategies (shadow signals)

Regime dekh kar sahi strategy chunti hai; har signal/score alag log hota hai taake saboot bane kaun si asal mein kaam karti hai. Yeh panchon abhi **shadow signals** hain — challenge trade sirf 80+ score aur tamam risk sharaait par hoti hai.

1. **Rubber-Band Engine (BTC bullish/trend):** BTC mazboot move de to lagging altcoin (correlation high, distance-in-ATR kam, volume barh raha ho) catch-up entry signal.
2. **Shadow Sniper (sideways/range):** coin VWAP/EMA20 se 2.0–2.5 ATR neechay, BTC crash na ho, lambi neeche wick ke baad wapas close = liquidity sweep entry, target mean.
3. **Coiled Spring (squeeze/breakout):** ATR 20 ghantay ki kam tareen satah par, BTC correlation kam, 1.8 guna volume ke saath range se oopar close = entry signal, ATR trailing stop.
4. **Healthy Dip (Claude):** market filter 4h BTC EMA200 ke oopar aur EMA50 barh raha ho, warna signal nahi; coin 4h EMA50 ke oopar; 1h dip EMA20/50 tak aaya ho aur qeemat EMA20 wapas paar karay; RSI(14) 35–45 se wapas 45 ke oopar; volume 20-candle ausat se zyada; 7 din mein BTC se behtar coin pasand hai (RS 7d musbat log hota hai). Exit khaaka: stop 1.5×ATR, target stop ka 2 guna.
5. **GHOST-LADDER (DeepSeek):** **sirf ranging/consolidation regime mein trade, trending regime mein bot bahar — ye no-trade filter hi 80/20 ka asal raaz hai.** 15m range/session high-low pehchano, wick sweep ka intezaar karo baghair body close ke (body close range ke andar wapas), phir 5m displacement candle (mazboot green body), entry us ke retest par (range low ke qareeb, close oopar). Tamam candles band honi chahiyein. **Order-flow proxy** (candle body vs wick ratio) score/log mein hai — asal order-flow data public nahi milta, yeh candle ki shakal se bana andaza hai. DeepSeek ke sirf chaar indicators: ATR(14), ADX(14) + EMA 50/200 slope, Volume Profile/session VWAP, order-flow proxy; RSI/MACD jaan boojh kar nahi liye kyunke lagging hain — hamaray score mein hain, ikhtilaf note hai, abhi hataye nahi, saboot shadow se aayega.

## Challenge risk aur kill-switch

- Ek waqt mein **1 shadow trade**, risk **2%** (10 USDT par $0.20 fees samait hisaab), position balance ka zyada se zyada **50%** (10 par takreeban 5 USDT, Claude), **stop 3.5% se door ho to skip**, RR kam az kam 1:1.5, expected profit cost ka kam az kam 5 guna warna reject. **Martingale/averaging down mana hai.**
- **Spot cap:** position account se zyada kabhi nahi — risk 2% aur stop 1% ho to 200% capital chahiye jo spot par namumkin hai, is liye quantity cash tak mehdood rehti hai (code check, leverage nahi).
- **$10 min-notional deewar:** 0.5% risk = $0.05, position exchange minimum (1–5 USDT) se takra sakti hai — yehi wajah hai ke chhota account asal market mein mushkil hai; paper hisaab isay chhupata nahi.
- **Circuit breaker:** **2 haar ke baad din band** (Claude sakht qaida; purana 2 ghantay cooldown is se kam sakht tha), 3 haar par kam az kam 6 ghantay — jo waqt zyada door ho wohi cooldown. **Balance 8 USDT par halt** karke jaanch (drawdown 12% halt 10 se 8.8 par pehle aata hai, dono rakhe hain).
- **Kill-switch (sakht wala):** rozana nuqsan **1.5%** par rukna (ChatGPT; Agent 3 ne 2% aur Agent 2 ne 5% kaha tha), haftawar **5%**, peak se max drawdown **12%** par halt mode jab tak wajah jaanch na ho. **Revenge trading mana hai** — haar ke baad badla lene wali trade kabhi nahi, cooldown lazmi hai.
- **Correlated portfolio cap:** kul khula risk kabhi **1.5%** se zyada nahi; BTC regime volatile/bearish ho to zyada se zyada 1 trade. **Zyada se zyada 2 khuli positions** (ChatGPT) live paper ke liye note hai (qawaid abhi nahi badlay); challenge mein ek trade pehle se hai.
- **Partial exit ladder (DeepSeek, config se on/off, default on):** **50% 1R par, 30% 2R par, baqi 20% trailing** — fees/slippage har hisay par lagti hai. Maujooda single target se farq: 1R par aadha munafa band ho jata hai, baqi hissa target (2R se pehle aaye to), trailing ya time-stop par band hota hai. Stop aur partial ek hi candle mein hon to mehfooz qaida stop pehle hai.
- **Phase:** $10→$25 calibration, $25→$50 compounding, $50→$100 trailing stop (trailing sirf challenge shadow mein, stop sirf oopar jata hai).
- **Zinda rehna asal paimana hai (DeepSeek):** `dream-report` mein challenge ki **umar din** aur zinda/halt haalat gini jati hai. Pehle **200 paper trades**, win ratio kam az kam **60%** aur positive expectancy, tab asal paisay ki baat — maujooda sakht shartein is ke oopar barqarar hain.
- Paper fees/slippage kul **0.30%** (fees 0.1+0.1, slippage 0.05+0.05) config se, 0.15–0.30% hadd ke andar.

## 10x ka saaf hisaab (zamanat nahi)

- Risk 0.5%, win 80%, RR 1:1.5 (expectancy 1.0R): 10x ke liye takreeban **462 trades**.
- Gemini ka hisaab: 0.5% risk par 10x ke liye **405–698 trades**, saboot ke baad 1.5% risk par **135–233**.
- Risk 2%, win 60%, RR 1:1.5 (expectancy 0.5R): takreeban **231 trades**. Risk 5% par takreeban 93, lekin account khatam honay ka khatra bohat zyada.
- Agent 3 ka hisaab: friction ke baad 10x trades bohat barh jati hain — masalan 60% win, RR 1.5, risk 1% par takreeban **673 trades**.
- Claude ka andaza: **0.4% ausat munafa per trade** par 10 guna ke liye takreeban **575 trades**.
- Yeh sab hadaf hai, waada nahi. Asal parakh exact ginti se hogi.

## Hourly workflow

**scanner → analysis → signal scoring → risk filter → paper execution → journal → learning**

Har ghantay: pehle tamam coins scan, phir regime/indicator analysis, phir Market Agreement Score aur RS ranking, phir risk filter (friction, kill-switch, cooldown), phir sirf eligible setup ki paper (shadow) execution, phir journal/signal log, aur aakhir mein learning (weights log). **Nayi tabdeeli pehle backtest/shadow mein parkhi jati hai**, live qawaid saboot ke baghair nahi badaltay.

## Proof lock aur asal paisay se pehle ki sharaait

- **Proof lock (Agent 3):** 100–150 band paper trades (2–3 mukhtalif BTC regime samait) se pehle core parameters baar baar nahi badlay jayenge. ChatGPT ki warning bhi record hai: $10→$100 aur 80% win **zamanat nahi**, 100–200 simulated trades ka data chahiye; asal paisay se pehle 200–300 wali sakht shart barqarar hai.
- **Claude ki paper pass shartein:** girti market samait backtest, kam az kam 100 paper trades, fees ke baad munafa, profit factor 1.3 se oopar (sakht 1.5 barqarar), max drawdown 15% se kam (sakht 12% barqarar), aur **30–50 trades ke baad ek waqt mein sirf ek qaida badlo**.
- Promotion sharaait: net expectancy **+0.15R se oopar**, profit factor **1.5 se oopar** (sakht wala), max drawdown **12% se kam**, paper trades **150+**, aur **aakhri manzoori Chief ki**.
- `dream-report` mein profit factor, max drawdown, fees ke baad equity, win rate, ausat jeet/haar, trade + rejected/signal log aur market context sab ginna jata hai.

## Chalana

```bash
export PYTHONPATH=src
python3 -m paper_trade_bot dream-scan            # dry-run, ledger nahi badalti
python3 -m paper_trade_bot dream-scan --execute  # sirf challenge shadow ledger
python3 -m paper_trade_bot dream-report
```

## v0.8.0 — Gemini hourly 2026-12-24 18:56 PKT (teeno agents)

18:56 scan: live paanchon FAIL, dream LINK 93 choppy, XRP 91, BNB 81, ETH/SOL 80 — sab friction 0.24-0.32R (hadd 0.20R) par reject, koi trade nahi. Agent 1 (Neon, "Chief Ka Trading Bot Plan"), Agent 2 (Helium High, "Trading Bot Plan") aur Agent 3 Risk Critic (Neon High) teeno ka mutafiq faisla: **friction gate 0.20R sakhti sahi hai, kamzor nahi hoga** (0.24R par breakeven win rate 49.6%, 0.32R par 52.8%, RR 1:1.5 par). Implement hua, sirf shadow/diagnostic, live qawaid barqarar:

- **Friction decomposition:** har score ke saath fees R + slippage R + stop % alag; spread ka public data nahi to `spread_pct: null` ("data nahi"), andaza nahi. Breakeven win rate bhi gini jati hai.
- **Virtual pullback-limit shadow logger:** 80+ friction-rejected coin par limit = qeemat - 0.5 ATR, fill sirf limit se 0.05% neechay janay par (wick touch fill nahi), 2 ghantay window, phir would-win/would-lose/no-fill. Koi order nahi lagta.
- **Rejected 80+ counterfactual:** 1H/4H/24H move record; 30-50 records ke baad hi gate ka saboot bane ga, hindsight warning barqarar.
- **Shadow score cap:** choppy cap 75, volume 0.8 guna se kam par cap 79 — sirf diagnostic, asal score/eligibility nahi badaltay (choppy pehle hi no-trade hai).
- **Dropped-candle breakdown:** har interval (1h/15m/4h/5m) alag ginti; 18:56 ke 30 = 10 coins x 3 intervals, har coin/interval 1 forming candle aam hai.
- **Macro label:** "intraday (1H EMA50) bullish, HTF daily unconfirmed" — live daily FAIL se takrao ka label saaf.

19:05 PKT execute scan mein 6 rejected counterfactual + 6 pullback shadow records darj (LINK/BNB/XRP/ETH/DOGE/BTC), challenge 10.00 USDT band 0. Qaida badalnay wali koi suggestion nahi aayi; leverage/risk/checklist kamzor karne ki koi baat implement nahi hui.

## v0.8.1 — Hourly 2026-12-24 19:56 PKT (candle dedupe; Gemini chats signed-out)

19:56 scan: live paanchon FAIL (daily band candle 2026-12-23: BTC 47,070.74, ETH 1,526.29, SOL 59.23, BNB 453.95, XRP 0.7750; trend/tasdeeq/stop/FOMO adhooray). Dream 13 coins: BNB 87, LINK 87 choppy cap 75, XRP 86, ETH 84, DOGE 83, BTC 81 — sab friction 0.239-0.323R (hadd 0.20R) aur/ya choppy/scout-volume par reject, koi shadow trade nahi. Live 1,000.00 USDT band 0 win 0 lose 0; challenge 10.0000 USDT band 0 win 0 lose 0 drawdown 0.0%.

Teeno Gemini chats is ghantay signed-out miliं (Agent 1 "Chief Ka Trading Bot Plan" aur Agent 2 "Trading Bot Plan" device verification par ruki, Agent 3 "Risk Critic Validation" signed-out; ghalat account ke khatray par koi message nahi bheja gaya). Report tayyar likhi hai: goal hidden_files/gemini-report-2026-12-24-1956.md. Koi nayi Gemini suggestion nahi aayi, is liye qaida badalnay wali koi cheez implement nahi hui.

Asal masla jo scan ne pakra: 19:05 aur 19:56 execute scan ek hi band 1H candle par thay, qeematein/scores bilkul wohi, aur BNB rubber_band signal_log mein do dafa ginna gaya (purana duplicate record history mein barqarar hai, delete nahi kiya). Fix v0.8.1 (sirf shadow/diagnostic, live qaida nahi badla): har score aakhri band 1H candle ka open-time rakhta hai; signal, rejected counterfactual, pullback, RS ranking aur universe records usi candle time se dedupe hotay hain — ek band candle = ek record. Purane records jin mein candle time nahi, woh usi ghantay ke scan par roke jatay hain. Tests 152/152.
20:08 PKT verification execute scan (nayi band 1H candle) par pehli shadow trade khuli: NEARUSDT score 82.75 trending, entry 2.2525, stop 2.2097, target 2.3168, risk 0.2000 USDT (challenge 2% shadow), position 4.9950 USDT, entry fee 0.0050; equity 9.9950, cash 5.0000, band 0 win 0 lose 0. ETH 93 / DOGE 92 / XRP 90 / LINK 89 choppy / BNB 85 / BTC 84 / INJ 83 / SUI 83 choppy / SOL 82 / ARB 82 friction ya scout-volume par reject; counterfactual kul 16, pullback 14, signal log 6, universe 3 — naye records candle time ke saath darj huay.

## v0.9.0 — Coins 150+ do-marhala scan (Chief hukm 2026-12-24 20:22 PKT)

Chief ne kaha: 80+ mein koi trade nahi mili to coins double karke 150+ karo. Qaiday dheelay nahi huay — sirf mauqay zyada dekhe jatay hain:

- **Pehla marhala:** MEXC public 24hr tickers se 160 zyada quote-volume USDT coins. Liquidity hadd 75,000 USDT/24h config mein hai (250,000 par sirf 66 coin eligible thay; tokenized-equity bahar karnay ke baad 75,000 hadd par universe ke 160 coin asal mein 87,000+ volume walay hain). Stablecoin, leveraged token, blacklist meme/hype aur tokenized-equity pattern (base ON par khatam) bahar hain. Nayi listing ki tareekh public ticker mein nahi milti, is liye liquidity hadd hi hifazat hai, andaza nahi.
- **Halki jaanch:** ghair-watchlist coin 24h change -2% se +20% ke andar candidate banta hai (+20% se garam chase nahi). Light score: momentum 40, liquidity percentile 35, BTC se relative strength 25. Yeh sirf chunaav hai, trade ka faisla nahi.
- **Doosra marhala:** behtreen 30 candidate + maujooda 13 watchlist coin = 43 coins par mukammal dream score, tamam intervals ki sirf band candles. Candidate scout hai: volume 2 guna, funding jaanch (sirf 80+ scout par, API bojh kam), friction 0.20R, choppy/macro gates aur **aadha size** (risk aur position cap dono aadhe), zyada se zyada ek scout position (challenge mein ek trade ki hadd pehle se hai).
- **API bojh:** mehdood fetch workers (config 6) aur request waqfa; universe fail ho to watchlist scan jaari rehta hai, saaf log ke saath. Scan output mein universe exact tadaad, deep candidate, mukammal score walay coins, 80+ ginti, gates par rukay aur wajah ki ginti, aur scan waqt aata hai. `--execute` par yeh sab universe_log mein darj hota hai.

## v0.9.1 — Claude adaptive actual-risk accounting (2026-12-24 20:56 PKT)

Claude ki pehli adaptive report par bug tasdeeq hua: position cap ke baad bhi risk_amount intended 0.20 USDT likha rehta tha, jabke NEAR trade ka asal risk taqreeban 0.11 USDT tha, is liye R aadha dikhta. Fix: intended_risk aur actual_risk (quantity x stop doori + entry fee + stop exit fee/slippage) alag, risk_amount = actual_risk, r_multiple = PnL/actual_risk, accounting_version 2, puranay records ke liye fallback. Partial-exit hissa min_notional_usdt 5 se chhota ho to partial nahi, poora exit. Note (implement nahi): friction ke liye maujooda/pullback/chaura-stop teen shadow record QAIDA-TABDEELI hai, faisla 100 resolved har raasta + 4 hafte par; intraday/daily alignment tag sirf diagnostic, filter 100 records se pehle nahi; counterfactual/pullback/shadow alag khatay barqarar.

## v0.9.2 — Gemini hourly 2026-12-24 20:56 PKT (teeno agents Neon)

20:57 scan: live paanchon FAIL, universe 160, mukammal score 43, 80+ 19, gates pass 3 (NEAR 83, ENA 80, AERO 92), NEAR shadow khuli honay par nayi trade nahi. Teeno Gemini agents mutafiq: score inflation ka ishara hai (19/43 = 44.2%), lekin qaida saboot ke baghair nahi badlega. Implement (sirf diagnostic/shadow, live qaida barqarar): capacity_blocked counterfactual alag bucket (gates pass, sirf 1-position cap, incumbent tag, rejected_gate se mix nahi); score-bucket (90+/85-89/80-84/70-79/60-69) + sub-score layers + block_reasons + htf_aligned tag har counterfactual par; exact score 2-decimal print (79.75 ab 80 nahi dikhega — 19 vs 21 ginti wala masla); universe log mein exact 80+ scores aur bucket ginti; khuli trade ki hourly nigrani log (hours_open, MFE/MAE R, macro, sirf log dast-andazi nahi). Actual-risk wala bug v0.9.1 (PR #11) mein pehle hi theek ho chuka tha. QAIDA TABDEELI backlog (implement nahi): HTF-unconfirmed cap/penalty, same-candle best-candidate ranking, choppy pre-score cap, coin-specific spread friction — sab 30+ resolved saboot ke baad.
