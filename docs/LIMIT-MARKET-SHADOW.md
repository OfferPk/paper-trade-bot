# Limit-vs-Market Entry Shadow Capture

Chief/Gemini HAAN 2027-01-02 13:01 PKT. Sirf shadow report hai —
gate, volume≥3, 120-second hadd, size, entry ya exit qaida nahi
badla. Sirf farzi paisa, asal paisa/login/order kabhi nahi.
Hadaf kharch ke baad musbat expectancy hai, jeet sharah nahi.

## Masla

Market entry par spread/phislan expectancy khaati hai magar limit
entry se bachat ka saboot jama nahi hota, aur signal waqt ki
order-book haalat baad mein ledger/candles se nahi nikal sakti.

## Tareeqa

- Signal par **koi extra API call nahi**: 12:01 order-book depth
  capture wali hi call ke best_bid/best_ask/mid se shadow intent
  banta hai (`data/limit_market_shadow_events.jsonl`). Long limit =
  best_bid, short limit = best_ask. Is liye entry dair aur 120s
  latency par asar sifar (Gemini shart).
- 60 second fill ka faisla **baad mein** hota hai: snapshot refresh
  (lagatar scan har job ke baad, ya `limit-market-shadow` command)
  usi exact 60s window ke asal public aggTrades (Binance mirror,
  bina key/login, timeout 2s, ek refresh mein zyada se zyada 10
  pending) parh kar faisla likhta hai.
- Fill sirf **trade-through** par: long mein koi trade limit se
  neechay, short mein limit se oopar. Sirf touch =
  `touch_only_unfilled`, fill nahi — queue position maloom nahi,
  touch ko fill ginna optimistic dhoka hoga.
- Unfilled/missed alag track hain (Gemini shart):
  `touch_only_unfilled`, `unfilled_missed`, `unfilled_no_trades`.
  Depth fail ho to `book_unavailable` (unfilled nahi gina jata).
  Data na milay to 5 koshish/7 din baad `data_gap`, andaza nahi.
- Bachat conservative assumption: fee market/limit dono 0.05%
  (maker fee bachat ka dawa nahi); bachat = qeemat farq + entry
  slippage 0.02% notional, sirf filled par.
- Band trade embedded depth dedupe_key se jurta hai: market
  expectancy har signal banam hypothetical limit expectancy har
  signal, jahan missed signal 0 gina jata hai (mauqa khonay ka
  kharch bhi hisaab mein hai). Window-end harkat filled banam
  missed alag dikhti hai (adverse selection ishara).

## Hadd

Resolved signal 30 se kam hon to `sample_chhota_saboot_nahi` —
bachat ya nuqsan ka pakka dawa nahi, aur qaida is shadow se nahi
badalta. Qaida tabdeeli sirf saboot + Chief hukm se hogi.

Snapshot: `docs/library/limit-market-shadow.json`, dashboard par
**Limit-vs-Market Shadow** hissa. Command: `limit-market-shadow`.
