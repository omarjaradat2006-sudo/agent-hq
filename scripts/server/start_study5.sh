#!/usr/bin/env bash
# Start ROUND 5 of the Growth Architect research study: 24 hours from now (research 0-18 h, write-up 18-24 h).
#   cd ~/agent-hq && git pull -q && bash scripts/server/start_study5.sh
# Safe to run again: it never duplicates cron lines and never resets progress or the stop time (kept in ~/growth-research/round5/).
set -u
REPO=~/agent-hq
R=~/growth-research/round5
mkdir -p "$R"/notes "$R"/work ~/logs
chmod +x "$REPO"/scripts/server/run_study5.sh
KEY=$( set -a; . ~/.agent-hq.env >/dev/null 2>&1; [ -n "${GEMINI_API_KEY_RESEARCH:-}" ] && echo research || { [ -n "${GEMINI_API_KEY:-}" ] && echo shared; } )
if [ -z "$KEY" ]; then
  echo "Round 5 NOT started: no GEMINI_API_KEY_RESEARCH or GEMINI_API_KEY in ~/.agent-hq.env"; exit 1
fi
python3 "$REPO"/agents/study5/study5.py init >>~/logs/study5-run.log 2>&1 || { echo "Round 5 NOT started: setup failed, see ~/logs/study5-run.log"; exit 1; }
END_EPOCH=$(python3 -c "import json,datetime;s=json.load(open('$R/state.json'))['started'];print(int((datetime.datetime.fromisoformat(s)+datetime.timedelta(hours=24)).timestamp()))")
echo "$END_EPOCH" > "$R/END_EPOCH"
rm -f "$R/FINISHED"
# Cron: a chunk every 20 min (minutes 17/37/57, clear of the other jobs and of rounds 3-4) + one finish run at the exact stop time.
RUN="$REPO/scripts/server/run_study5.sh"
FIN=$(date -d "@$END_EPOCH" '+%-M %-H %-d %-m')
{ crontab -l 2>/dev/null | grep -v '# growth-study5'
  echo "17,37,57 * * * * $RUN chunk # growth-study5"
  echo "$FIN * $RUN finish # growth-study5"
} | crontab -
nohup setsid bash "$RUN" chunk >/dev/null 2>&1 &
ENVS=$( set -a; . ~/.agent-hq.env >/dev/null 2>&1; echo "Tavily: $([ -n "${TAVILY_API_KEY:-}" ] && echo on || echo 'off (free search)')" )
echo "Round 5 started $(date -d "@$((END_EPOCH - 86400))" '+%a %b %-d %-I:%M %p') ($KEY Gemini key, $ENVS): first chunk running now, then every 20 min; research stops $(date -d "@$((END_EPOCH - 21600))" '+%a %b %-d %-I:%M %p'), final files by $(date -d "@$END_EPOCH" '+%a %b %-d %-I:%M %p') in ~/growth-research/round5/ + round5.zip."
