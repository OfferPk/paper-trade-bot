# Dream Strategy — 10 Dollar se 100 Dollar (Shadow Challenge)

Chief ka hadaf (2026-12-24 18:29 PKT): Muse, Gemini agents aur ChatGPT mil kar ek trading agent train karein jo **10 dollar se 100 dollar** bana sakay, har ghantay multiple coins dekhay samjhay, aisi dream strategy banaye jo ab tak kisi ne na banayi ho.

**Khuli warning pehle:** $10→$100 (10x) aur 80/20 dono baray hadaf hain, **zamanat koi nahi**. Win rate se zyada **positive expectancy** ahem hai. Har ghantay zabardasti trade (mahinay takreeban 720 trades) fees/spread/slippage se $10 kha jayegi — is liye **scan har ghantay, trade sirf quality setup par**. 80% win + chhota target ek jaal hai: bari haar chhoti jeeton ko kha sakti hai.

**Usool (ChatGPT Blueprint):** **Profit se pehle Survival, Survival ke baad Consistency.**

**Sakht hadd:** yeh engine **SHADOW/CHALLENGE mode** mein hai — alag farzi **10 USDT** ledger (`data/challenge_10_to_100.json`). Live paper account (1,000 USDT, 8-point checklist, risk 0.5%) ko haath nahi lagta aur qawaid pehli 30 band trades tak nahi badaltay. Challenge risk 2% **sirf shadow hisaab** mein hai, live mein nahi. Asal paisa/exchange login kabhi nahi jab tak Chief khud real ka hukm na dein. Leverage nahi.

## Teen Gemini rehnumaiyon ka mila hua engine

1. **Gemini Agent 1 (Neon)** — chat "Chief Ka Trading Bot Plan" (https://gemini.google.com/app/951d246d283cc4ba): **Regime-Adaptive Confluence Engine** — pehle market regime (trending/ranging/choppy), har ghantay har coin ko 100 mein se score, sirf 80+ par trade, 4 indicator layer, self-learning weights.
2. **Gemini Agent 2** — chat "Trading Bot Plan" (https://gemini.google.com/app/76253e9782d8fb9b; Neon high demand ki wajah se jawab **Helium High** model se aaya, yeh record yahan rakha hai): **RAMS** — regime gatekeeper, liquidity-sweep trap entry, cross-coin relative strength, sakht risk aur asal paisay se pehle ki sharaait.
3. **Gemini Agent 2 profile (Neon)** — chat "Chief Ka Trading Bot Plan" (https://gemini.google.com/app/951d246d283cc4ba): 3 regime strategies — **Rubber-Band Engine, Shadow Sniper, Coiled Spring** — shadow signals ke tor par.
4. **Gemini Agent 3 (Risk Critic, Neon)** — chat "Risk Critic Validation" (https://gemini.google.com/app/aa90e233353f27c5): red-team sakht qawaid — friction gate, correlated cap, kill-switch, proof lock.
5. **ChatGPT (teesra rehnuma, Free plan)** — chat "Trading Strategy Plan" (https://chatgpt.com/c/6b2d1f58-f1ec-83e8-98e1-9f9ce77461ea): **"Chief's Dream Strategy — Blueprint V1.0"** Hybrid Multi-Coin Adaptive Strategy — Market Agreement Score weights, OBV/MACD/Volume Profile, Cross-Coin Relative Strength Rotation, rozana 1.5% sakht hadd. **v0.5.0 mein is ka behtreen hissa mila diya gaya hai.**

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
| Khuli positions | 1 challenge | zyada se zyada 2 (ChatGPT) | challenge **1**, live note **zyada se zyada 2** |

## Engine kaisay chalta hai (`src/paper_trade_bot/dream.py`)

- **Coins pool:** BTC/ETH macro compass (direction filter); core **SOL, BNB, XRP, LINK, AVAX**; momentum scout **SUI, DOGE, NEAR** sirf jab volume aam se **2 guna** ho. Low-cap meme/hype **blacklist** config mein hai (PEPE, SHIB, FLOKI, BONK, WIF).
- **Data:** MEXC public klines **1H + 15m** (bina login/key), source+waqt record. Funding rate / order-book imbalance sirf public data milay to log hota hai, warna **"data nahi" saaf log**, andaza nahi. Open interest ka tasdeeq-shuda public source tay nahi, is liye woh bhi "data nahi" log hota hai.
- **Regime gatekeeper:** trending mein pullback/breakout-retest, sideways (ranging) mein mean-reversion/liquidity sweep, **choppy/khabar/kam liquidity mein no-trade**. Regime ADX + EMA slope + ATR% se pehchana jata hai.
- **Market Agreement Score 100 mein se, 5 hisay** (ChatGPT Blueprint weights, config mein, har hissa alag print/log): **trend 25** (EMA 20/50/200 1H+15m, ADX), **momentum 20** (VWAP, RSI 14, MACD histogram), **volume 20** (relative volume spike kam az kam 1.5 guna, OBV simt, volume delta andaza), **structure 20** (pichlay 24h high-low zone, HH/HL structure, volume profile POC andaza, BTC ke muqablay relative strength), **volatility 15** (ATR hadd).
- **Volume Profile andaza:** aakhri 72 candles ki typical price (H+L+C)/3 ko 12 qeemat khano mein rakh kar har khane mein candle ka volume jama hota hai; sab se zyada volume wala khana POC andaza hai aur value area woh hissa hai jismein 70% volume aa jaye. Yeh candle data se bana **andaza** hai, exchange ka asal tick profile nahi — code/docs mein "estimate" saaf likha hai.
- **Cross-Coin Relative Strength Rotation:** har dream-scan mein tamam coins BTC ke muqablay 24h relative strength se rank hotay hain aur top rotation umeedwar print/log hota hai. Ranking sirf observation hai, akeli buy signal nahi.
- **80+ score sirf high-priority observation hai, auto buy nahi** — shadow trade tab bhi tamam gates (friction, regime, macro, circuit breaker, kill-switch) pass honay par hoti hai; warna koi trade nahi.
- **ATR dynamic stop/target:** stop 1.5×ATR, target kam az kam 1:1.5 risk-reward.
- **Friction gate (Agent 3):** expected target round-trip cost (fees+slippage, kul 0.30%) ka kam az kam **5 guna** ho, **aur** friction **0.20R se zyada ho to reject** — stop itna tight na ho ke fees hi edge kha jayen. Pehlay asal scan (2026-12-24 18:33 PKT) mein XRP 80 score par bhi friction 0.27R ki wajah se reject hua — yehi sakhti asal hai.
- **Self-learning weights:** har band shadow trade ke baad layer weights ka log aur hadd ke andar chhoti tabdeeli (`data/dream_weights.json`), sirf shadow score mein, wajah ke saath. **Overfitting warning:** chhoti ginti par weights badalna khud ko dhoka hai; live qawaid is se kabhi nahi badaltay.

## Teen regime strategies (shadow signals)

Regime dekh kar sahi strategy chunti hai; har signal/score alag log hota hai taake saboot bane kaun si asal mein kaam karti hai. Yeh teeno abhi **shadow signals** hain — challenge trade sirf 80+ score aur tamam risk sharaait par hoti hai.

1. **Rubber-Band Engine (BTC bullish/trend):** BTC mazboot move de to lagging altcoin (correlation high, distance-in-ATR kam, volume barh raha ho) catch-up entry signal.
2. **Shadow Sniper (sideways/range):** coin VWAP/EMA20 se 2.0–2.5 ATR neechay, BTC crash na ho, lambi neeche wick ke baad wapas close = liquidity sweep entry, target mean.
3. **Coiled Spring (squeeze/breakout):** ATR 20 ghantay ki kam tareen satah par, BTC correlation kam, 1.8 guna volume ke saath range se oopar close = entry signal, ATR trailing stop.

## Challenge risk aur kill-switch

- Ek waqt mein **1 shadow trade**, risk **2%** (10 USDT par $0.20), RR kam az kam 1:1.5, expected profit cost ka kam az kam 5 guna warna reject. **Martingale/averaging down mana hai.**
- **Spot cap:** position account se zyada kabhi nahi — risk 2% aur stop 1% ho to 200% capital chahiye jo spot par namumkin hai, is liye quantity cash tak mehdood rehti hai (code check, leverage nahi).
- **$10 min-notional deewar:** 0.5% risk = $0.05, position exchange minimum (1–5 USDT) se takra sakti hai — yehi wajah hai ke chhota account asal market mein mushkil hai; paper hisaab isay chhupata nahi.
- **Circuit breaker:** 2 lagataar haar par 2 ghantay cooldown, 3 haar par 6 ghantay.
- **Kill-switch (sakht wala):** rozana nuqsan **1.5%** par rukna (ChatGPT; Agent 3 ne 2% aur Agent 2 ne 5% kaha tha), haftawar **5%**, peak se max drawdown **12%** par halt mode jab tak wajah jaanch na ho. **Revenge trading mana hai** — haar ke baad badla lene wali trade kabhi nahi, cooldown lazmi hai.
- **Correlated portfolio cap:** kul khula risk kabhi **1.5%** se zyada nahi; BTC regime volatile/bearish ho to zyada se zyada 1 trade. **Zyada se zyada 2 khuli positions** (ChatGPT) live paper ke liye note hai (qawaid abhi nahi badlay); challenge mein ek trade pehle se hai.
- **Phase:** $10→$25 calibration, $25→$50 compounding, $50→$100 trailing stop (trailing sirf challenge shadow mein, stop sirf oopar jata hai).
- Paper fees/slippage kul **0.30%** (fees 0.1+0.1, slippage 0.05+0.05) config se, 0.15–0.30% hadd ke andar.

## 10x ka saaf hisaab (zamanat nahi)

- Risk 0.5%, win 80%, RR 1:1.5 (expectancy 1.0R): 10x ke liye takreeban **462 trades**.
- Gemini ka hisaab: 0.5% risk par 10x ke liye **405–698 trades**, saboot ke baad 1.5% risk par **135–233**.
- Risk 2%, win 60%, RR 1:1.5 (expectancy 0.5R): takreeban **231 trades**. Risk 5% par takreeban 93, lekin account khatam honay ka khatra bohat zyada.
- Agent 3 ka hisaab: friction ke baad 10x trades bohat barh jati hain — masalan 60% win, RR 1.5, risk 1% par takreeban **673 trades**.
- Yeh sab hadaf hai, waada nahi. Asal parakh exact ginti se hogi.

## Hourly workflow

**scanner → analysis → signal scoring → risk filter → paper execution → journal → learning**

Har ghantay: pehle tamam coins scan, phir regime/indicator analysis, phir Market Agreement Score aur RS ranking, phir risk filter (friction, kill-switch, cooldown), phir sirf eligible setup ki paper (shadow) execution, phir journal/signal log, aur aakhir mein learning (weights log). **Nayi tabdeeli pehle backtest/shadow mein parkhi jati hai**, live qawaid saboot ke baghair nahi badaltay.

## Proof lock aur asal paisay se pehle ki sharaait

- **Proof lock (Agent 3):** 100–150 band paper trades (2–3 mukhtalif BTC regime samait) se pehle core parameters baar baar nahi badlay jayenge. ChatGPT ki warning bhi record hai: $10→$100 aur 80% win **zamanat nahi**, 100–200 simulated trades ka data chahiye; asal paisay se pehle 200–300 wali sakht shart barqarar hai.
- Promotion sharaait: net expectancy **+0.15R se oopar**, profit factor **1.5 se oopar** (sakht wala), max drawdown **12% se kam**, paper trades **150+**, aur **aakhri manzoori Chief ki**.
- `dream-report` mein profit factor, max drawdown, fees ke baad equity, win rate, ausat jeet/haar, trade + rejected/signal log aur market context sab ginna jata hai.

## Chalana

```bash
export PYTHONPATH=src
python3 -m paper_trade_bot dream-scan            # dry-run, ledger nahi badalti
python3 -m paper_trade_bot dream-scan --execute  # sirf challenge shadow ledger
python3 -m paper_trade_bot dream-report
```
