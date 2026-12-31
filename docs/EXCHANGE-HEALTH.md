# Exchange Health Scoreboard

Chief idea 3, faisla 2026-12-31 16:08 PKT. Sirf jaanch/report hai;
koi gate, entry, exit ya sizing qaida nahi badalta. Sirf farzi paisa.

- Har asal exchange koshish (klines, live price, universe) darj hoti
  hai: mexc/binance/okx, natija ok/timeout/http_error/network/
  data_fail, latency ms, waqt PKT.
- Ginti ghantay-war (PKT) banti hai, saath pichlay 24 ghantay aur
  48 ghantay ki tareekh. Health label: theek >=95% kamyabi,
  kamzor >=80%, warna kharab; data na ho to data_nahi.
- Events: data/exchange_health_events.jsonl (append-only, 7 din
  retention). Snapshot: docs/library/exchange-health.json, mobile
  dashboard (docs/index.html) ke Exchange Health hissay mein dikhta
  hai. Lagatar scan har job ke baad snapshot taaza karta hai.
- Report: `python3 -m paper_trade_bot.cli exchange-health`
- Recording best-effort hai: fail ho jaye to scan kabhi nahi rukta.
  Test/fake opener wali koshish darj nahi hoti taake scoreboard
  sirf asal scan ka saboot rahe.
