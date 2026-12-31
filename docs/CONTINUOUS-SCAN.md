# Lagatar Paper Scan

Chief hukm 2026-12-31 15:38 PKT: bot scan Muse ke andar lagatar
chale, scheduled agent runs ki hadd par na rukay.

## Kya chalta hai

- Hook `paper-trade-continuous-scan` har 30 second poll karta hai.
- `scalp-scan --execute` har 5 minute candle slot par.
- `cohort-scan --execute` har :01 aur :31 PKT, sirf 120-second
  signal-age khirki ke andar.
- Hook script canonical copy: `deploy/continuous-scan-hook.sh`.
- Entry/exit, kill-switch/daily hadd ya scan failure par hook wake
  karke WhatsApp report bhejta hai; routine scan par silent rehta
  hai, scheduled agent run kharch nahi hota.
- Sirf paper/shadow farzi paisa. Asal paisa, login ya order kabhi nahi.
- Gates, volume>=3, risk/daily-loss/kill-switch bilkul nahi badlay.

## Duplicate hifazat

Har `--execute` command `data/.scan-execute.lock` ka shared lock
leti hai. Scalp/cohort/dream scan `data/scan_slots.json` mein apna
candle slot pehle claim karta hai. Hook aur koi scheduled scan ek hi
slot par aa jayen to doosra exit 75 ke saath skip hota hai, duplicate
paper trade nahi khulta. 2026-12-31 16:00 scalp slot par ye live
sabit hua: pehla scan completed, doosri koshish skipped_duplicate.

## Log aur state

Goal hidden_files mein:

- `continuous-scan.jsonl` — har job ka structured record, summary lines.
- `continuous-scan.log` — poori scan output, waqt ke saath (rotate 10MB).

Hourly :01 report isi log se pichlay ghantay ki entry/exit uthaye gi;
scheduled agent dobara scan execute nahi karega.

## Recovery

Hook Muse runtime mein saved hai aur ordinary shell proxy setup
mein chalta hai, jahan public exchange data milta hai. Hourly :01
scheduled report pehle `hooks.list` se hook enabled check karegi.
Hook missing/disabled ho to canonical script se dobara add/update,
dry_run aur enable karegi. Security check rukay to override nahi,
exact rukawat report hogi, Chief se dobara haan nahi maangi jayegi.

Systemd unit `deploy/paper-trade-continuous-scan.service` sirf
reference hai aur jaan-boojh kar disabled hai: 2026-12-31 test mein
systemd context ke andar egress proxy timeout deta raha aur data
adhura aaya, jabke hook context mein 16:00 scalp 60 coins aur
16:01 cohort data_fail 0 ke saath mukammal hua. Service enable
karne se woh hook ke slot claim karke data-fail scan chala sakti
hai, is liye enable na karein.
