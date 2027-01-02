# Latency Capture — candle-close se faislay tak

Chief/Gemini HAAN 2027-01-02 14:01 PKT. Sirf report/shadow
saboot hai, qaida tabdeeli nahi. Sirf farzi paisa, asal
paisa/login/order kabhi nahi.

## Kya log hota hai

Har cohort check (execute scan) par, mojooda local timestamps
reuse karke — extra API call bilkul nahi:

- candle close waqt + close qeemat
- scan shuru, candle fetch shuru/khatam
- live ticker fetch shuru/khatam + live qeemat/source
- gate faisla waqt (signal_at ke foran baad)
- stage-wise dair: candle fetch, live fetch, live se gate,
  scan shuru se faisla (second)
- faisla umar (candle close se gate tak) aur 120 second hard
  hadd se faasla/breach nishan — hadd barqarar hai, ye sirf
  naap hai
- candle close se live qeemat tak harkat %/bps; signal simt
  ho to adverse bps alag

Signal par ye record trade ke saath `latency_capture` ke tor
par chipakta hai, taake band natija (kharch ke baad net)
seedha latency se juray. Dedupe slot+symbol+timeframe+candle
par hai, dohra record nahi banta. Dry-run par record nahi.

## Report

- Command: `latency-capture`
- Snapshot: `docs/library/latency-capture.json`
- Dashboard: https://offerpk.github.io/paper-trade-bot/ par
  **Latency Capture** hissa; lagatar scan har job ke baad
  snapshot taaza karta hai
- Event log: `data/latency_capture_events.jsonl`

Band natija latency bucket mein: faisla 60s ke andar,
60–120s, 120s se der, maloom nahi — har bucket band/win/lose,
win %/lose %, net aur kharch ke baad expectancy sample
warning ke saath.

## Hadd

Tez banam der expectancy ka pakka muqabla latency-juri band
30+ ke baad hi hoga. Purani trades par latency record nahi
tha, woh maloom-nahi rahengi — andaza kabhi nahi. Gate,
volume≥3, 120s hadd, size, entry/exit is capture se nahi
badaltay; qaida tabdeeli sirf saboot + Chief hukm se hogi.
