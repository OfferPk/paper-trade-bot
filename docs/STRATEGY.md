# Strategy — Design v3 (80/20, Gemini rehnumai shamil)

Chief ka hukm 2026-12-24: bot is tarah design ho ke win ratio **80/20** ho — 80% trades win, 20% lose. Saath saaf qaida: 80% ki zamanat koi nahi, aur sirf ratio kaafi nahi. Ek bara nuqsan kai chhoti jeeton ko kha sakta hai, is liye har report mein **expectancy** (ausat trade ka natija, PKR/trade aur R mein) bhi naapa jata hai. Stop:target 1:1.5 ho to sirf 40% jeet par bhi hisaab barabar rehta hai.

## Market

- **PSX shares**, leverage ke baghair, sirf khareed (long). Rupay mein hisaab, din ke waqt market (Peer–Jumeraat 09:32–15:30 PKT, Jummah do session).
- Crypto abhi nahi: licence nizam adhoora, 24/7 tez harkat.
- Offshore forex nahi: Pakistan ke rehne walay ke liye ijazat-shuda nahi, leverage ka khatra.
- Watchlist: **OGDC, PPL, MEBL, LUCK, ENGROH** (ENGRO ka maujooda PSX symbol ENGROH hai — symbol hamesha tasdeeq karo).
- Farzi sarmaya: **PKR 100,000**. Farzi fees 0.25% khareed + 0.25% farokht.

## Raftaar aur hadd

- Mahinay mein **2–3 chuninda trades**, haftay mein zyada se zyada **1 nayi trade**.
- Ek waqt mein zyada se zyada **2 positions**, kam az kam **50% cash** hamesha bacha rahe.
- Ek position ki qeemat zyada se zyada PKR 25,000 (fees mila kar).
- Hold 3–10 trading din; **time stop 10 trading din** — latkana mana hai.
- Haftay ka farzi nuqsan 2% ho jaye to nayi trade band.

## 8-point checklist (tamam 8 lazmi)

| Point | Shart |
|---|---|
| (a) Trend | Daily trend trade ki simt mein; qeemat 20-din ausat se oopar aur ausat barh rahi ho. Girti hui chhuri pakarna mana hai. |
| (b) Jagah | Entry mazboot Support/Demand zone ke qareeb (zone se 3% ke andar). Darmiyan mein latki qeemat par trade nahi. |
| (c) Teen tasdeeq | Kam az kam 3: structure (higher-high/higher-low ya support qaim), momentum (RSI/MACD divergence ya reversal), aam se zyada volume green candle par. Sector mustahkam ho to izafi tasdeeq. |
| (d) Stop/Target | Stop support ke neechay, target ka faasla stop se kam az kam **1.5 guna** (behtar 2 guna). Stop ka faasla 1–4% ke darmiyan. Resistance entry ke bohat qareeb ho to trade nahi. |
| (e) Risk | Pehli 30 band trades tak har trade par **0.5% (PKR 500)** risk; chhutti/weekend se pehle 0.25%. 30 ke baad jaanch par zyada se zyada 1%, sirf expectancy musbat ho to. |
| (f) Khabar | Bari khabar, SBP monetary policy, company result ya book-closure walay din trade nahi. |
| (g) Haar ki hadd | Ek din mein 2 lagataar nuqsan hon to aglay din tak ruko. Lagataar 2 haar ke baad jaanch lazmi. |
| (h) FOMO nahi | Qeemat tay-shuda entry zone mein ho; zone se 2% se zyada oopar ja chuki ho to entry nahi. |

**No-trade filter:** kam volume, upper/lower lock ki taraf bhaagti qeemat, lagataar girti market, sirf afwah, purana/kharab data, is haftay ki trade ho chuki ho — in sab par trade nahi.

## Position size

`shares = risk_pkr / (entry − stop)`, position value ki hadd (PKR 25,000 fees mila kar) ke andar. Misal: risk 500, entry 100, stop 98 → 249 shares.

## Ratio ki chaal-bazi band hai

Stop-loss peechay hatana ya bara karna, nuqsan wali position latkana, girti qeemat par aur khareedna (averaging down), fees se chhota target rakh kar jeet ginna — sab mana hai. Har band trade ginti mein aati hai: fees ke baad munafa = win, nuqsan = lose, barabar = breakeven.

## Naap aur seekhnay ka chakkar

- Har report mein exact ginti: kul band trades, win, lose, breakeven, win ratio %, ausat munafa, ausat nuqsan, expectancy, kul farzi munafa/nuqsan.
- Har band trade ka **post-mortem** lazmi: qaida toota? achanak market harkat? indicator fail? Post-mortem Gemini chat "PSX Paper Trading" mein bhi jata hai.
- **Qawaid pehli 30 band trades tak nahi badlay jayenge.** Ratio ki pehli parakh 30 par, pakka ratio 50–100 par. Mahinay mein 2–3 trades ka matlab hai 30 trades mein takreeban ek saal — yeh sabr hi design ki qeemat hai.
- 30 par ratio 80% se kam ho to har nuqsan ka post-mortem jama karke kamzor filter hatao, ek waqt mein **ek** cheez badal kar checklist ka naya version banao.
- Ratio kam ho lekin expectancy musbat ho to target chhota karke ratio ki chaal nahi chalni.

## Indicators (code mein)

SMA, EMA, RSI (Wilder), MACD, support/resistance zone (haaliya swing low), volume ratio, structure (HH/HL), bullish RSI divergence — sab `src/paper_trade_bot/indicators.py` mein, sirf standard library.

## Sakht hadd

Sirf paper trade, farzi paisa. Asal paisa/account/order/broker login kabhi nahi, jab tak Chief khud real trading ka hukm na dein.
