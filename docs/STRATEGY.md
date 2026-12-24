# Strategy — Design v4 (Crypto Spot, 80/20)

Chief ka hukm 2026-12-24 17:36 PKT, lafz-ba-lafz: **"PSX py ni crypto mai trade karna hum ny mexc ya binance mai our daily trade karna hai"**. Is hukm se PSX phase band hai aur bot crypto spot par hai. 80/20 hadaf, 8-point checklist, risk hadd aur exact ginti barqarar hain.

Saaf qaida pehle: 80% win ki zamanat koi nahi, aur sirf ratio kaafi nahi. Ek bara nuqsan kai chhoti jeeton ko kha sakta hai, is liye har report mein **expectancy** (ausat trade ka natija, USDT/trade aur R mein) bhi naapa jata hai. Stop:target 1:1.5 ho to sirf 40% jeet par bhi hisaab barabar rehta hai.

## Market aur source

- **Crypto spot, sirf khareed (long). Leverage/futures/margin bilkul nahi**, jab tak Chief khud na kahen.
- Watchlist: **BTCUSDT, ETHUSDT, SOLUSDT, BNBUSDT, XRPUSDT** (config se).
- Qeematein **MEXC public klines** se (primary; 2026-12-24 ko is server se bina login/API key ke live verified). **Binance fallback** hai lekin `api.binance.com` is server se HTTP 451 (geo-block) deta hai. Dono fail hon to saaf error, andazay se qeemat kabhi nahi.
- Sirf public price data hai — exchange login, API key ya asal order ka koi rasta code mein nahi.
- Farzi sarmaya: **1,000 USDT**. Farzi fees 0.1% khareed + 0.1% farokht (assumption hai, kisi exchange ki asal fee ka dawa nahi).
- PSX phase band: farzi PKR 100,000 barqarar, 0 band trades, 0 munafa/nuqsan. Purana record `data/ledger.json` ki `history.psx_phase` aur decision log mein mehfooz hai, kuch delete nahi hua.
- Crypto 24/7 hai aur achanak bari harkat hoti hai — is liye ATR stop, chhota risk aur daily hadd ki sakhti wazeh hai. Pakistan mein crypto licence nizam ki haalat asal paisay se pehle Chief ke saath dobara jaanchi jayegi; filhal sirf farzi paisa hai.

## Raftaar aur hadd

- **Daily scan** poori watchlist par (roz, weekend shamil — market band nahi hoti).
- Nayi trade zyada se zyada **1 per day**, sirf checklist pass honay par. Daily ka matlab roz zabardasti trade nahi hai.
- Ek waqt mein zyada se zyada **2 positions**, kam az kam **50% cash (USDT)** hamesha bacha rahe.
- Ek position ki qeemat zyada se zyada 250 USDT (fees mila kar).
- Hold ka plan 7 calendar din tak; **time stop 7 din** — latkana mana hai.
- Haftay ka farzi nuqsan 2% ho jaye to nayi trade band. Lagataar 2 haar ke baad jaanch lazmi.

## 8-point checklist (tamam 8 lazmi)

| Point | Shart |
|---|---|
| (a) Trend | Daily trend trade ki simt mein; qeemat 20-din SMA se oopar aur ausat barh rahi ho. Girti hui chhuri pakarna mana hai. |
| (b) Jagah | Entry mazboot Support/Demand zone ke qareeb (zone se 4% ke andar). Darmiyan mein latki qeemat par trade nahi. |
| (c) Teen tasdeeq | Kam az kam 3: structure (higher-high/higher-low ya support qaim), momentum (RSI/MACD divergence ya reversal), aam se zyada volume green candle par. Poora market mustahkam ho to izafi tasdeeq. |
| (d) Stop/Target | Stop support ke neechay ya 1.5×ATR (jo mehfooz ho), faasla 1.5–6% hadd mein; target ka faasla stop se kam az kam **1.5 guna** (behtar 2 guna). Resistance entry ke bohat qareeb ho to trade nahi. |
| (e) Risk | Pehli 30 band trades tak har trade par **0.5% (5 USDT)** risk. 30 ke baad jaanch par zyada se zyada 1%, sirf expectancy musbat ho to. |
| (f) Khabar | Bari khabar walay din trade nahi: Fed/CPI, exchange hack, listing/delisting jaisi khabar. Yeh flag agent/Chief tay karke deta hai, code andazay se khabar nahi parhta. |
| (g) Haar ki hadd | Lagataar 2 haar ya ek din mein 2 nuqsan hon to rukna aur jaanch lazmi. |
| (h) FOMO nahi | Qeemat entry zone mein ho; zone se 2.5% se zyada oopar ja chuki ho to entry nahi. |

**No-trade filter:** kam volume, achanak pump/dump ke peechay bhaagna, lagataar girta market, sirf afwah, purana/kharab data, aaj ki trade ho chuki ho — in sab par trade nahi.

## Position size

`quantity = risk_usdt / (entry − stop)`, fractional quantity (crypto mein BTC ka hissa bhi khareeda ja sakta hai), position value ki hadd (250 USDT fees mila kar) ke andar, quantity floor hoti hai taake hadd kabhi na toote. Misal: risk 5 USDT, entry 100, stop 98 → quantity takreeban 2.4975.

## Exit jaanch

Roz daily candle ke **high/low** se stop/target parkha jata hai, kyunke 24/7 market mein stop din ke andar chhu sakta hai. Ek hi candle mein stop aur target dono chhue hon to **stop pehle** gina jata hai — mehfooz andaza, munafa barha kar nahi dikhana.

## Ratio ki chaal-bazi band hai

Stop-loss peechay hatana ya bara karna, nuqsan wali position latkana, girti qeemat par aur khareedna (averaging down), fees se chhota target rakh kar jeet ginna — sab mana hai. Har band trade ginti mein aati hai: fees ke baad munafa = win, nuqsan = lose, barabar = breakeven.

## Naap aur seekhnay ka chakkar

- Har report mein exact ginti: kul band trades, win, lose, breakeven, win ratio %, ausat munafa, ausat nuqsan, expectancy (USDT/trade aur R), kul farzi munafa/nuqsan.
- Har band trade ka **post-mortem** lazmi: qaida toota? achanak market harkat? indicator fail?
- **Qawaid pehli 30 band trades tak nahi badlay jayenge.** Ratio ki pehli parakh 30 par, pakka ratio 50–100 par.
- 30 par ratio 80% se kam ho to har nuqsan ka post-mortem jama karke kamzor filter hatao, ek waqt mein **ek** cheez badal kar checklist ka naya version banao.
- Ratio kam ho lekin expectancy musbat ho to target chhota karke ratio ki chaal nahi chalni.

## Indicators (code mein)

SMA, EMA, RSI (Wilder), MACD, **ATR (Wilder)**, support/resistance zone (haaliya swing low), volume ratio, structure (HH/HL), bullish RSI divergence — sab `src/paper_trade_bot/indicators.py` mein, sirf standard library.

## Sakht hadd

Sirf paper trade, farzi paisa. Asal paisa/account/order ya exchange login/API key kabhi nahi, jab tak Chief khud real trading ka hukm na dein. Real trading ka waqt Chief tay karein ge.

## Gemini suggestions — hourly report loop (2026-12-24 18:19 PKT hukm)

Chief ka hukm: bot ki tafseeli report har ghantay Gemini ko jayegi, Gemini research karke suggestions dega, durust suggestions code mein implement hongi. Sirf shukriya wala chakkar nahi chalega.

Pehli hourly report (2026-12-24 takreeban 18:20 PKT) par Gemini ki 4 suggestions aayeen, chaaron **v0.3.0 mein implement** hain. Gemini ne khud kaha ke yeh live qawaid nahi badaltin — checklist, risk 0.5%, 8-point aur 80/20 hadaf barqarar hain, qawaid pehli 30 band trades tak band hain:

1. **BTC Regime & Correlation Logger** (`diagnostics.py`): har scan par `btc_regime` flag (BTC 20-din SMA se oopar/neechay, SMA slope, ATR%) aur watchlist correlation matrix (30 din daily returns) log hota hai. Wajah: BTC girnay par baqi coins aam tor par saath girtay hain, do positions ek hi move par dohra correlated risk ban sakti hain. Yeh sirf diagnostic hai, trade block nahi karta.
2. **Shadow Rejection Tracker** (`shadow.py`, `data/shadow_tracker.json`): jo setup checklist par FAIL ho woh record hota hai (symbol, waqt, qeemat, adhooray point, farzi entry/stop/target, distance-in-ATR, BTC regime) aur aglay 7 din farzi natija track hota hai — would-win, would-lose ya time-stop, fees+slippage ke saath. **Hindsight bias warning:** yeh data sirf 30 band trades ke baad review ke liye hai; do-teen rejected trades oopar chali jayen to jazbaati ho kar qaida dheela karna mana hai. Shadow record trade nahi hai, account par asar nahi. Pehle records 2026-12-24 17:39 PKT scan ke 5 FAIL coins hain.
3. **Simulated Slippage + Fees:** config `fees.slippage_pct` default **0.05% entry aur exit dono par**, fees 0.1% + 0.1% ke saath paper execution, backtest aur shadow math mein lagta hai. Yeh farzi assumption hai, kisi exchange ki asal fee/slippage ka dawa nahi. Maqsad expectancy haqeeqat ke qareeb rakhna hai; numbers thore kam dikhenge, yehi sach hai.
4. **Distance-in-ATR Metric:** scan output mein support se doori % ke saath `distance_in_atr = (qeemat − support) / ATR(14)` bhi print/log hota hai, kyunke 4.7% doori BTC ke liye bohat zyada aur SOL ke liye mamooli ho sakti hai. Sirf display/log hai, live filter nahi; 30 trades ke baad evaluate hoga.


## Dream engine — 10 se 100 shadow challenge (v0.7.0, 2026-12-24 18:29 PKT)

Chief ka dream hadaf hai ke agent 10 dollar se 100 dollar bana sakay, har ghantay multiple coins dekh kar. Gemini Agent 1 (Regime-Adaptive Confluence Engine), Agent 2 (RAMS; jawab Helium High model se aaya, Neon high demand tha), Agent 2 profile ki 3 regime strategies (Rubber-Band, Shadow Sniper, Coiled Spring) Agent 3 Risk Critic ke sakht qawaid ChatGPT Blueprint V1.0 (Market Agreement Score weights, OBV/MACD, volume profile andaza, RS rotation, rozana 1.5% hadd) aur Claude plan (Healthy Dip, lookahead jaanch) aur DeepSeek GHOST-LADDER (ranging wick sweep, partial exit, tiers) aur Chief hukm par 160 coin do-marhala universe scan (30 deep candidate, gates sakht barqarar) mila kar **ek dream engine** banaya gaya hai. Usool: Profit se pehle Survival, Survival ke baad Consistency. Poori tafseel, ikhtilaf ki table aur 10x hisaab [DREAM-STRATEGY.md](DREAM-STRATEGY.md) mein hai.

Ahem hadd: dream engine **shadow/challenge mode** mein hai — alag farzi 10 USDT ledger, risk 2% sirf shadow hisaab mein. Live paper qawaid (8-point checklist, risk 0.5%, 1,000 USDT) pehli 30 band trades tak nahi badaltay. Scan har ghantay hota hai, 80+ score sirf high-priority observation hai (auto buy nahi); shadow trade tamam gates — friction (cost ka 5 guna + friction 0.20R se kam), regime, kill-switch (rozana 1.5%) — pass honay par hoti hai. Hourly workflow: scanner → analysis → scoring → risk filter → paper execution → journal → learning; nayi tabdeeli pehle backtest/shadow. 10x zamanat nahi; asal paisa proof lock aur Chief ki manzoori ke baghair kabhi nahi.
