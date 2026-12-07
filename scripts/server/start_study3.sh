#!/usr/bin/env bash
# Start ROUND 3 of the Growth Architect research study: 48 hours from now (research 0-36 h, write-up 36-48 h).
#   cd ~/agent-hq && git pull -q && bash scripts/server/start_study3.sh
# Safe to run again: it never duplicates cron lines and never resets progress or the stop time (kept in ~/growth-research/round3/).
set -u
REPO=~/agent-hq
R=~/growth-research/round3
mkdir -p "$R"/notes "$R"/work ~/logs
chmod +x "$REPO"/scripts/server/run_study3.sh
KEY=$( set -a; . ~/.agent-hq.env >/dev/null 2>&1; [ -n "${GEMINI_API_KEY_RESEARCH:-}" ] && echo research || { [ -n "${GEMINI_API_KEY:-}" ] && echo shared; } )
if [ -z "$KEY" ]; then
  echo "Round 3 NOT started: no GEMINI_API_KEY_RESEARCH or GEMINI_API_KEY in ~/.agent-hq.env"; exit 1
fi
python3 "$REPO"/agents/study3/study3.py init >>~/logs/study3-run.log 2>&1 || { echo "Round 3 NOT started: setup failed, see ~/logs/study3-run.log"; exit 1; }
END_EPOCH=$(python3 -c "import json,datetime;s=json.load(open('$R/state.json'))['started'];print(int((datetime.datetime.fromisoformat(s)+datetime.timedelta(hours=48)).timestamp()))")
echo "$END_EPOCH" > "$R/END_EPOCH"
rm -f "$R/FINISHED"
# Cron: a chunk every 20 min (minutes 9/29/49, clear of the other jobs) + one finish run at the exact stop time. Other lines are kept.
RUN="$REPO/scripts/server/run_study3.sh"
FIN=$(date -d "@$END_EPOCH" '+%-M %-H %-d %-m')
{ crontab -l 2>/dev/null | grep -v '# growth-study3'
  echo "9,29,49 * * * * $RUN chunk # growth-study3"
  echo "$FIN * $RUN finish # growth-study3"
} | crontab -
nohup setsid bash "$RUN" chunk >/dev/null 2>&1 &
echo "Round 3 started $(date -d "@$((END_EPOCH - 172800))" '+%a %b %-d %-I:%M %p') ($KEY Gemini key, Ad Library: $( set -a; . ~/.agent-hq.env >/dev/null 2>&1; [ -n "${META_AD_LIBRARY_TOKEN:-}" ] && echo on || echo off)): first chunk running now, then every 20 min; research stops $(date -d "@$((END_EPOCH - 43200))" '+%a %b %-d %-I:%M %p'), final files by $(date -d "@$END_EPOCH" '+%a %b %-d %-I:%M %p') in ~/growth-research/round3/ + round3.zip."
