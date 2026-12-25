# Exchanges — bot kahan try kar sakta hai (Chief hukm 2026-12-25)

Usool: sirf paper/shadow farzi paisa. Asal paisa, account, order,
exchange login ya API key kabhi nahi jab tak Chief khud real ka hukm
na dein aur pass shartein poori hon (200-300 paper trades, profit
factor 1.5+, drawdown 12% se kam, Chief manzoori). Jo cheez key/login
maange woh istemal nahi hoti, sirf yahan note hai.

## Live jaanch 2026-12-25 21:13 PKT (is server se, BTCUSDT, bina key)

| Exchange | Public data bina key | Natija | Qeemat |
|---|---|---|---|
| MEXC | Haan, /api/v3 klines/ticker | 200 OK (primary) | 49,412.79 |
| Binance api.binance.com | Haan magar geo-block | HTTP 451 | — |
| Binance data-api.binance.vision | Haan, market-data-only mirror | 200 OK (confirm source) | 49,411.58 |
| OKX | Haan, /api/v5/market candles/ticker | 200 OK (teesra source) | 49,413.20 |
| Kraken | Haan, public ticker/OHLC | 200 OK (note, abhi code mein nahi) | 49,456.10 |
| KuCoin / Coinbase | Haan, public stats/ticker | 200 OK (note) | 49,329.60 / 49,385.95 |
| Bybit | Public endpoints hain magar geo-block | HTTP 403 CloudFront country block | — |

## Bot/API ijazat

Yeh sab exchanges official API deti hain jis se bot trading allow hai,
magar asal order ke liye account + API key lazmi hai — woh rasta band
hai. Testnet/demo (Binance Spot Testnet/Demo, Bybit testnet/demo, OKX
demo header) bhi key/account maangtay hain, is liye istemal nahi.
Hamara bot sirf public qeematein parh kar farzi ledger mein trade
likhta hai; kisi exchange par order nahi jata.

## Tries double (2026-12-25)

- Scalp scan coins 30 se 60, dream deep candidate 30 se 60,
  universe 160 barqarar.
- Har 5-minute try mein do exchanges (MEXC + Binance mirror) ginni
  jati hain: total try = coins x 2, exact hisaab report mein.
- Signal par cross-exchange tasdeeq: Binance mirror qeemat se farq
  0.5% se zyada ho ya tasdeeq na milay to signal reject, wajah log.
- Risk haddain double NAHI huin: daily loss, kill-switch, liquidation
  accounting, position cap sab sakht barqarar. Tries zyada, khatra
  wahi.
- Ek source fail ho to doosra jaari (mexc -> binance -> okx tartib),
  saaf log, andaza kabhi nahi. Sirf band candles.
