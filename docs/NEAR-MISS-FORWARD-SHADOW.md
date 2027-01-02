# Near-Miss Forward Shadow (sirf saboot)

Chief/Gemini HAAN 2027-01-02 18:01 PKT. Jo candidate baqi
tamam gates pass karke sirf volume>=3 par rukay, un ke farzi
entry/stop/target par forward natija aggregated shadow mein
kharch ke baad net ke saath log hota hai.

**Duplicate audit:** 6-diary near-miss sparse scan qeemat aur
flat cost par hai. Ye us se aagay hai: volume-only subset,
band candles ke high/low, asal max-hold 24 ghantay,
fee+slippage+funding, same-candle stop-first tie-break.

**Shartein:**
- Resolution deferred hai (snapshot refresh par), entry
  raastay par extra blocking API call nahi; group cap,
  2-second timeout, attempt hadd, cache dedupe.
- Zero-lookahead: sirf faislay ke baad khulne wali band
  candles. Faislay wali candle ka high/low istemal nahi.
- Coverage adhoori ho to pending/data_gap, andaza nahi.
- Band 30 se kam gate par koi dawa nahi; QAIDA-TABDEELI
  NONE, volume>=3/120s/size/entry/exit nahi badla.

**Enhancements:** grouped deferred fetch + cache; stop-first
aur gap-open asal exit; cost breakdown; direction/timeframe/
volume-bucket aggregated + profit factor; data-gap alag.

**Files:** `src/paper_trade_bot/near_miss_forward_shadow.py`,
resolution cache
`data/near_miss_forward_shadow_resolutions.jsonl`, snapshot
`docs/library/near-miss-forward-shadow.json`, command
`near-miss-forward-shadow`. Lagatar scan har job ke baad
snapshot taaza karta hai.

Sirf farzi paisa, asal paisa/login/order kabhi nahi. Qaida
tabdeeli saboot + Chief hukm se hi.
