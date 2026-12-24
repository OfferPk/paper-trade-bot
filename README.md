# Paper Trade Bot (PSX, sirf farzi paisa)

Chief ke hukm (2026-12-24) par bana hua paper-trading bot. Yeh bot PSX shares par **farzi (virtual) paisay** se trade seekhta hai: qeemat fetch karta hai, 8-point checklist par parkhta hai, aur sirf checklist pass honay par farzi ledger mein trade darj karta hai.

## Sakht hadd

- **Sirf paper trade.** Asal paisa, asal account, asal order ya broker login ka koi rasta is code mein hai hi nahi.
- Real trading ka waqt Chief khud tay karein ge; tab tak yeh bot farzi paisay par hi rahega.
- Farzi munafa asal munafay ki zamanat nahi hai.

## Hadaf aur design

- Win ratio **80/20** ka hadaf, saath **expectancy** (ausat trade ka natija) lazmi naapa jata hai — ek bara nuqsan kai chhoti jeeton ko kha sakta hai.
- Mahinay mein 2–3 chuninda trades, haftay mein zyada se zyada 1 nayi, ek waqt mein zyada se zyada 2 positions, kam az kam 50% cash.
- **8-point checklist** tamam lazmi: trend, support/demand zone, kam az kam 3 tasdeeq (structure, momentum, volume), stop:target kam az kam 1:1.5, risk pehli 30 band trades tak 0.5%, bari khabar nahi, haar ki hadd, FOMO nahi.
- Time stop 10 trading din. Farzi fees 0.25% khareed + 0.25% farokht.
- Qawaid pehli 30 band trades tak nahi badlay jayenge; ratio ki pehli parakh 30 par hogi.
- Watchlist: OGDC, PPL, MEBL, LUCK, ENGROH. Farzi sarmaya PKR 100,000.

Poori tafseel: [docs/STRATEGY.md](docs/STRATEGY.md) · Seekhay huay sabak: [docs/LESSONS.md](docs/LESSONS.md) · Pehli report: [docs/REPORT-2026-12-24.md](docs/REPORT-2026-12-24.md)

## Chalana kaisay hai

Python 3.12, sirf standard library — koi pip install nahi chahiye.

```bash
cd paper-trade-bot
export PYTHONPATH=src

# Watchlist ko checklist par parkho (CSV data se)
python3 -m paper_trade_bot scan --data data/sample_ohlcv.csv --symbol SAMPLE --allow-stale

# Farzi khareed — dry-run default hai, ledger nahi badalti
python3 -m paper_trade_bot buy --data prices.csv --symbol OGDC
# Asal farzi darj karne ke liye:
python3 -m paper_trade_bot buy --data prices.csv --symbol OGDC --execute

# Stop/target/time-stop jaancho
python3 -m paper_trade_bot check-exits --price OGDC=280.5 --execute

# Exact ginti wali report
python3 -m paper_trade_bot report
python3 -m paper_trade_bot report --output report.md

# Backtest (historical CSV par wohi checklist)
python3 -m paper_trade_bot backtest --data data/sample_ohlcv.csv --symbol SAMPLE
```

Data CSV ka format: `date,symbol,open,high,low,close,volume`. HTTP JSON source chahiye to `config.json` mein `data.price_url_template` tay karo (maslan `https://example.com/ohlcv/{symbol}.json`, jawab list ya `{"candles": [...]}`); source aur fetch waqt har dafa record hota hai. Purana (stale) ya kharab data ho to bot trade rok deta hai.

**Note:** `data/sample_ohlcv.csv` **SYNTHETIC farzi sample** hai, asal market data nahi — sirf bot test karne ke liye hai.

## Structure

```
config.json                  # watchlist, risk, checklist thresholds, fees
data/ledger.json             # farzi account, positions, band trades, faislay, sabak
data/sample_ohlcv.csv        # SYNTHETIC sample (asal data nahi)
docs/STRATEGY.md             # design v3 mukammal
docs/LESSONS.md              # seekhay huay sabak
docs/REPORT-2026-12-24.md    # pehli exact report
src/paper_trade_bot/
  indicators.py              # SMA, EMA, RSI, MACD, support/resistance, volume, structure
  checklist.py               # 8-point checklist, har point pass/fail + wajah
  risk.py                    # position sizing, risk-reward, hadd jaanch
  ledger.py                  # JSON ledger (atomic), paper buy/close, ratio + expectancy
  data.py                    # CSV + HTTP JSON fetch, stale/bad data jaanch
  backtest.py                # historical data par checklist (lookahead nahi)
  report.py                  # markdown report exact ginti ke saath
  cli.py                     # scan / buy / check-exits / report / backtest
tests/                       # unittest
```

Numbers `config.json` se aatay hain, code mein hardcode nahi — bot apni library/config fetch karke us ke mutabiq chalta hai.

## Tests

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```
