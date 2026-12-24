# Paper Trade Bot (Crypto Spot, sirf farzi paisa)

Chief ke hukm (2026-12-24 17:36 PKT: "PSX py ni crypto mai trade karna hum ny mexc ya binance mai our daily trade karna hai") par bot ab **crypto spot** par **farzi (virtual) paisay** se trade seekhta hai: MEXC/Binance ki asal public qeematein fetch karta hai, daily poori watchlist ko 8-point checklist par parkhta hai, aur sirf checklist pass honay par farzi ledger mein trade darj karta hai.

## Sakht hadd

- **Sirf paper trade.** Asal paisa, asal account, asal order, exchange login ya API key ka koi rasta is code mein hai hi nahi. Sirf public price data (bina login/key ke) istemal hota hai.
- **Live account mein leverage/futures/margin bilkul nahi** — sirf spot long (khareed). Config mein leverage on ho to bot ruk jata hai. Chief hukm 2026-12-24 22:53 PKT par 50x/100x sirf **alag shadow experiment** mein hai (farzi paisa, asal order kabhi nahi): [docs/LEVERAGE-EXPERIMENT.md](docs/LEVERAGE-EXPERIMENT.md)
- Real trading ka waqt Chief khud tay karein ge; tab tak yeh bot farzi paisay par hi rahega.
- Farzi munafa asal munafay ki zamanat nahi hai.

## Qeemat ka source

- **MEXC primary:** `https://api.mexc.com/api/v3/klines` — 2026-12-24 ko is server se bina key ke live verified hai.
- **Binance fallback:** `https://api.binance.com/api/v3/klines` — is server se HTTP 451 (geo-block) deta hai, is liye sirf configurable fallback hai. Dono fail hon to bot saaf error deta hai, andazay se qeemat kabhi nahi banti.
- Har qeemat ke saath source aur fetch waqt (PKT) likha jata hai. Purana (48 ghantay se zyada) ya kharab data ho to trade ruk jati hai. Sirf **band (closed) candles** signal mein jati hain — chalti incomplete candle fetch par gira di jati hai (lookahead mana hai, jhoota win ratio nahi banta).

## Hadaf aur design (v4)

- Win ratio **80/20** ka hadaf, saath **expectancy** (ausat trade ka natija, USDT/trade aur R mein) lazmi naapa jata hai — ek bara nuqsan kai chhoti jeeton ko kha sakta hai.
- **Daily scan** poori watchlist par; nayi trade zyada se zyada **1 per day**, ek waqt mein zyada se zyada 2 positions, kam az kam 50% cash. Daily ka matlab roz zabardasti trade nahi — mauqa ho to trade, warna wajah ledger mein.
- **8-point checklist** tamam lazmi: trend (20-din SMA), support/demand zone, kam az kam 3 tasdeeq (structure, momentum, volume), stop:target kam az kam 1:1.5, risk pehli 30 band trades tak 0.5% (5 USDT), bari khabar nahi (Fed/CPI/hack/listing), haar ki hadd, FOMO nahi.
- Crypto volatility ke liye **ATR stop**: stop support ke neechay ya 1.5×ATR, jo mehfooz ho; stop ka faasla 1.5–6% hadd mein. Time stop 7 calendar din (market 24/7 hai). Farzi fees 0.1% khareed + 0.1% farokht aur **slippage 0.05% entry/exit dono par** (assumption hai, kisi exchange ki asal fee ka dawa nahi) — expectancy haqeeqat ke qareeb rakhne ke liye.
- Qawaid pehli 30 band trades tak nahi badlay jayenge; ratio ki pehli parakh 30 par hogi.
- **Hourly Gemini loop (v0.3.0):** har ghantay tafseeli report Gemini ko, research suggestions durust hon to code mein implement. Pehli 4 suggestions lag chuki hain: BTC regime/correlation logger, shadow rejection tracker (FAIL setups ka 7-din farzi natija, `data/shadow_tracker.json`), slippage+fees math, distance-in-ATR metric. Yeh sab diagnostic/accounting hain, live qawaid nahi badaltay.
- Watchlist: BTCUSDT, ETHUSDT, SOLUSDT, BNBUSDT, XRPUSDT. Farzi sarmaya **1,000 USDT**. PSX phase (PKR 100,000, 0 band trades) band karke record `data/ledger.json` ki `history` mein mehfooz hai.
- **Dream engine (v0.9.0, shadow challenge):** Chief ka hadaf 10 dollar se 100 dollar. Usool: **Profit se pehle Survival, Survival ke baad Consistency.** Gemini Agent 1 (Regime-Adaptive Confluence Engine) + Agent 2 (RAMS) + 3 regime strategies (Rubber-Band, Shadow Sniper, Coiled Spring) + Agent 3 Risk Critic + ChatGPT Blueprint V1.0 (Market Agreement Score, OBV/MACD, RS rotation, rozana 1.5% hadd) + Claude plan (Healthy Dip, band-candle-only lookahead jaanch, sakht risk) + DeepSeek GHOST-LADDER (sirf ranging wick sweep, partial exit ladder, coin tiers, 160 coin universe) mila kar ek engine hai: har ghantay 160 coins ki halki jaanch, behtreen 30 candidate + 13 watchlist coins ko 100 mein se score, 80+ sirf high-priority observation hai (auto buy nahi), tamam gates pass honay par alag farzi **10 USDT challenge ledger** mein shadow trade. Live account/qawaid nahi badaltay, 10x zamanat nahi. Tafseel: [docs/DREAM-STRATEGY.md](docs/DREAM-STRATEGY.md)

Poori tafseel: [docs/STRATEGY.md](docs/STRATEGY.md) · Seekhay huay sabak: [docs/LESSONS.md](docs/LESSONS.md) · Report: [docs/REPORT-2026-12-24.md](docs/REPORT-2026-12-24.md)

## Chalana kaisay hai

Python 3.12, sirf standard library — koi pip install nahi chahiye.

```bash
cd paper-trade-bot
export PYTHONPATH=src

# Daily scan: poori watchlist, MEXC asal qeematein (dry, ledger nahi badalti)
python3 -m paper_trade_bot scan-all

# Ek pair parkho
python3 -m paper_trade_bot scan --symbol BTCUSDT

# Farzi khareed — dry-run default hai, ledger nahi badalti
python3 -m paper_trade_bot buy --symbol BTCUSDT
# Asal farzi darj karne ke liye:
python3 -m paper_trade_bot buy --symbol BTCUSDT --execute

# Stop/target/time-stop jaancho (daily candle high/low se)
python3 -m paper_trade_bot check-exits --execute

# Exact ginti wali report
python3 -m paper_trade_bot report

# Backtest (historical CSV par wohi checklist)
python3 -m paper_trade_bot backtest --data data/sample_ohlcv.csv --symbol SAMPLE

# Dream scan: har ghantay 160 universe halki jaanch + mukammal score (dry-run default)
python3 -m paper_trade_bot dream-scan
python3 -m paper_trade_bot dream-report

# Tez scalp scan 1m/3m/5m + 50x/100x leverage SHADOW hisaab (dry-run default)
python3 -m paper_trade_bot scalp-scan
python3 -m paper_trade_bot leverage-report
```

CSV data bhi chal sakta hai: `--data prices.csv` (format `date,symbol,open,high,low,close,volume`). **Note:** `data/sample_ohlcv.csv` **SYNTHETIC farzi sample** hai, asal market data nahi — sirf bot test karne ke liye hai.

## Structure

```
config.json                  # watchlist, exchange, risk, checklist thresholds, fees
data/ledger.json             # farzi USDT account, positions, band trades, faislay, sabak, PSX history
data/shadow_tracker.json     # FAIL setups ka 7-din farzi natija (diagnostic, trade nahi)
data/challenge_10_to_100.json # dream shadow challenge 10 USDT (live account alag hai)
data/leverage_experiment.json # 50x/100x leverage shadow experiment, har sleeve farzi 10 USDT
data/dream_weights.json      # self-learning weights log (sirf shadow score)
data/sample_ohlcv.csv        # SYNTHETIC sample (asal data nahi)
docs/STRATEGY.md             # design v4 mukammal
docs/LESSONS.md              # seekhay huay sabak
docs/REPORT-2026-12-24.md    # exact report
src/paper_trade_bot/
  indicators.py              # SMA, EMA, RSI, MACD, ATR, ADX, VWAP, OBV, volume profile andaza, structure
  checklist.py               # 8-point checklist, har point pass/fail + wajah
  risk.py                    # fractional position sizing, risk-reward, daily hadd jaanch
  ledger.py                  # JSON ledger (atomic), paper buy/close, ratio + expectancy
  data.py                    # MEXC/Binance public klines + CSV, stale/bad data jaanch
  backtest.py                # historical data par checklist (lookahead nahi)
  diagnostics.py             # BTC regime + correlation logger (sirf log)
  shadow.py                  # shadow rejection tracker (7-din farzi natija)
  dream.py                   # dream engine: regime, Market Agreement Score, RS ranking, strategies, challenge ledger
  leverage.py                # 1m/3m/5m scalp + 50x/100x leverage shadow (liquidation/fees hisaab)
  report.py                  # markdown report exact ginti ke saath
  cli.py                     # scan / scan-all / buy / check-exits / report / backtest / dream-scan / dream-report / scalp-scan / leverage-report
tests/                       # unittest
```

Numbers `config.json` se aatay hain, code mein hardcode nahi — bot apni library/config fetch karke us ke mutabiq chalta hai.

## Tests

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```
