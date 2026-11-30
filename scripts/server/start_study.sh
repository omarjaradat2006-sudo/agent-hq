#!/usr/bin/env bash
# Start the Growth Architect research study (runs until Wed Dec 2 2026, 8:00 PM Toronto). Safe to run again: it never
# duplicates cron lines and never resets the queue (progress is kept in ~/growth-research/queue.json).
#   cd ~/agent-hq && git pull -q && bash scripts/server/start_study.sh
set -u
REPO=~/agent-hq
R=~/growth-research
mkdir -p "$R"/notes "$R"/final/parts "$R"/final/code "$R"/transcripts ~/logs
chmod +x "$REPO"/scripts/server/run_study.sh
rm -f "$R/FINISHED"
KEY=$( set -a; . ~/.agent-hq.env >/dev/null 2>&1; [ -n "${GEMINI_API_KEY_RESEARCH:-}" ] && echo research || { [ -n "${GEMINI_API_KEY:-}" ] && echo shared; } )
if [ -z "$KEY" ]; then
  echo "Study NOT started: no GEMINI_API_KEY_RESEARCH or GEMINI_API_KEY in ~/.agent-hq.env"; exit 1
fi
python3 "$REPO"/agents/study/study.py init >>~/logs/study-run.log 2>&1 || { echo "Study NOT started: queue setup failed, see ~/logs/study-run.log"; exit 1; }
# Cron: a chunk every 20 min (minutes 9/29/49, clear of the other jobs), plus the 8 PM finish. Existing lines are kept.
RUN="$REPO/scripts/server/run_study.sh"
{ crontab -l 2>/dev/null | grep -v '# growth-study'
  echo "9,29,49 * * * * $RUN chunk # growth-study"
  echo "0 20 2 12 * $RUN finish # growth-study"
} | crontab -
nohup setsid bash "$RUN" chunk >/dev/null 2>&1 &
N=$(python3 -c "import json;print(len(json.load(open('$R/queue.json'))['tasks']))" 2>/dev/null || echo "?")
echo "Study started: $N tasks queued, first chunk running now, then every 20 min until Wed Dec 2 8:00 PM ($KEY Gemini key)."
