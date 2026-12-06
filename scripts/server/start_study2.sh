#!/usr/bin/env bash
# Start ROUND 2 of the Growth Architect research study: 24 hours from now (research 0-20 h, assembly 20-24 h).
#   cd ~/agent-hq && git pull -q && bash scripts/server/start_study2.sh
# Safe to run again: it never duplicates cron lines and never resets progress or the stop time (kept in ~/growth-research/round2/).
set -u
REPO=~/agent-hq
R=~/growth-research/round2
mkdir -p "$R"/notes "$R"/work ~/logs
chmod +x "$REPO"/scripts/server/run_study2.sh
KEY=$( set -a; . ~/.agent-hq.env >/dev/null 2>&1; [ -n "${GEMINI_API_KEY_RESEARCH:-}" ] && echo research || { [ -n "${GEMINI_API_KEY:-}" ] && echo shared; } )
if [ -z "$KEY" ]; then
  echo "Round 2 NOT started: no GEMINI_API_KEY_RESEARCH or GEMINI_API_KEY in ~/.agent-hq.env"; exit 1
fi
python3 "$REPO"/agents/study2/study2.py init >>~/logs/study2-run.log 2>&1 || { echo "Round 2 NOT started: setup failed, see ~/logs/study2-run.log"; exit 1; }
END_EPOCH=$(python3 -c "import json,datetime;s=json.load(open('$R/state.json'))['started'];print(int((datetime.datetime.fromisoformat(s)+datetime.timedelta(hours=24)).timestamp()))")
echo "$END_EPOCH" > "$R/END_EPOCH"
rm -f "$R/FINISHED"
# Cron: a chunk every 20 min (minutes 4/24/44, clear of the other jobs) + one finish run at the exact stop time. Other lines are kept.
RUN="$REPO/scripts/server/run_study2.sh"
FIN=$(date -d "@$END_EPOCH" '+%-M %-H %-d %-m')
{ crontab -l 2>/dev/null | grep -v '# growth-study2'
  echo "4,24,44 * * * * $RUN chunk # growth-study2"
  echo "$FIN * $RUN finish # growth-study2"
} | crontab -
nohup setsid bash "$RUN" chunk >/dev/null 2>&1 &
echo "Round 2 started ($KEY Gemini key): first chunk running now, then every 20 min; research stops $(date -d "@$((END_EPOCH - 14400))" '+%a %b %-d %-I:%M %p'), final files by $(date -d "@$END_EPOCH" '+%a %b %-d %-I:%M %p') in ~/growth-research/round2/ + round2.zip."
