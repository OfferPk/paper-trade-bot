# Slippage Diary — sirf report, qaida nahi

Chief faisla 2026-12-31 19:30 PKT (19:01 hourly ideas, idea 3):
har shadow signal par candle-close qeemat aur live entry qeemat
ka farq log ho, taake pata chale dair se entry kitna edge kha
rahi hai.

## Kya darj hota hai

Har shadow signal (cohort 15m/30m/60m, scalp 5m passed, dream
eligible, sympathy candidate, danger skill) par:

- source, symbol, direction, timeframe
- candle-close qeemat aur us ka waqt PKT
- live qeemat, waqt PKT aur source
- farq % / bps, adverse ya favourable (long mehnga = adverse,
  short sasta = adverse)
- signal age second aur delay bucket (on_time <=120s, delayed
  >120s — sirf label hai, 120-second hadd nahi badalti)
- stop distance mile to edge khaya hua R mein

## Kahan dikhta hai

- Mobile dashboard https://offerpk.github.io/paper-trade-bot/
  par **Slippage Diary** hissa (snapshot
  `docs/library/slippage-diary.json`, lagatar scan har job ke
  baad taaza karta hai)
- Command `slippage-diary` hourly report ke liye satrein deti hai
- Asal events `data/slippage_diary_events.jsonl` mein hain

## Qaiday barqarar

Ye sirf jaanch/report hai. Koi gate, volume>=3, 120-second hadd,
entry, exit ya sizing nahi badalta. Recording fail ho jaye to
scan kabhi nahi rukta. Sirf farzi paisa; asal paisa, login ya
order kabhi nahi.
