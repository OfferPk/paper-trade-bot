#!/usr/bin/env bash
set -euo pipefail
source "$HATCH_HOOK_RUNTIME"

# Chief hukm 2026-12-31: lagatar paper scan Muse ke andar, scheduled
# agent runs ke baghair. Hook ordinary shell proxy setup mein chalta
# hai; systemd service context mein egress proxy timeout deta hai,
# is liye asal scan yahan se hota hai. Sirf farzi paisa.
REPO="/home/hatch/workspace/paper-trade-bot/repo"
LOG_DIR="/home/hatch/workspace/goals/paper-trade-seekhna-farzi-paisa/hidden_files"
INDEX="$LOG_DIR/continuous-scan.jsonl"
mkdir -p "$HATCH_HOOK_STATE_DIR" "$LOG_DIR"
touch "$INDEX"

exec 9>"$HATCH_HOOK_STATE_DIR/continuous-scan.lock"
if ! flock -n 9; then
  silent "paper scan pehle se chal raha hai" '{"paper_only":true}'
  exit 0
fi

before="$(wc -l < "$INDEX" | tr -d ' ')"
set +e
output="$(cd "$REPO" && PYTHONPATH="$REPO/src" TZ=Asia/Karachi timeout 540 /usr/bin/python3 -m paper_trade_bot.cli continuous-scan --once due --log-dir "$LOG_DIR" 2>&1)"
status=$?
set -e
after="$(wc -l < "$INDEX" | tr -d ' ')"
new_events=""
if [ "$after" -gt "$before" ]; then
  new_events="$(tail -n "+$((before + 1))" "$INDEX")"
fi

payload="$(jq -cn \
  --argjson status "$status" \
  --arg output "$output" \
  --arg events "$new_events" \
  '{paper_only:true, exit_code:$status, output:$output, events:$events}')"
log "paper_scan_poll" "$payload"

if [ "$status" -ne 0 ]; then
  wake "Paper scan hook fail hua, exact rukawat log mein hai" "$payload"
  exit 0
fi
if printf '%s' "$new_events" | grep -Eq '"status": "(failed|timeout)"|ENTRY |EXIT |trade khuli|wallet band:|x band:|kill-switch|daily hadd|rozana hadd'; then
  wake "Paper scan entry/exit ya rukawat mili, log se exact report do" "$payload"
  exit 0
fi
silent "paper scan due job mukammal ya koi job due nahi" "$payload"
