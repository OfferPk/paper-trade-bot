# Tamam-Gates Vector Capture (sirf saboot)

Chief/Gemini HAAN 2027-01-02 16:01 PKT. Har cohort check par
tamam gates (volume, trend, EMA200 taraf, pullback, reclaim,
anti-chase, RSI, cost cap) ka pass/fail/missing ek saath
aggregated summary mein log hota hai.

**Kyun:** volume>=3 par 20/20 rukne se baqi gates pass thay ya
fail, ye saboot short-circuit mein chhup jata tha aur market
haal baad mein ledger se nahi nikal sakti.

**Shartein (Bot Manager):**
- Extra API call nahi — `candidate_diagnostics` pehle se
  memory mein hai, wohi reuse; 120s lag nahi barhta.
- Missing/NaN checks alag ginay jatay hain, pass kabhi nahi.
- 15:01 rvol baseline audit ke saath jor kar chalta hai.
- Sirf aggregated summary (dashboard par raw rows nahi).
- Live short-circuit rule bilkul nahi badla, QAIDA-TABDEELI NONE.

**Enhancements:** har gate pass/fail/missing + pass %;
failed-count taqseem, near-miss (1 fail), tamam-pass;
volume-fail subset mein baqi gates ki pass sharah (chhupa
saboot) aur volume-pass subset; direction/timeframe-wise
aggregated; pehla-fail banam tamam-fail (chhupay fail) muqabla;
dedupe (symbol+timeframe+candle) + sample warning.

**Files:** `src/paper_trade_bot/gate_vector_capture.py`,
event log `data/gate_vector_events.jsonl`, snapshot
`docs/library/gate-vector-capture.json`, command
`gate-vector-capture`. Lagatar scan har job ke baad snapshot
taaza karta hai. Sirf execute scan par record, dry-run par
nahi; fail ho to scan/entry kabhi nahi rukta.

Sirf farzi paisa, asal paisa/login/order kabhi nahi. Gate par
dawa baray sample (100+ check) ke baad, qaida tabdeeli saboot
+ Chief hukm se hi.
