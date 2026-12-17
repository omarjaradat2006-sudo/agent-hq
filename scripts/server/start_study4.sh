#!/usr/bin/env bash
# Start ROUND 4 of the Growth Architect research study: 48 hours from now (research 0-36 h, write-up 36-48 h).
#   cd ~/agent-hq && git pull -q && bash scripts/server/start_study4.sh
# Safe to run again: it never duplicates cron lines and never resets progress or the stop time (kept in ~/growth-research/round4/).
set -u
REPO=~/agent-hq
R=~/growth-research/round4
mkdir -p "$R"/notes "$R"/work ~/logs
chmod +x "$REPO"/scripts/server/run_study4.sh
KEY=$( set -a; . ~/.agent-hq.env >/dev/null 2>&1; [ -n "${GEMINI_API_KEY_RESEARCH:-}" ] && echo research || { [ -n "${GEMINI_API_KEY:-}" ] && echo shared; } )
if [ -z "$KEY" ]; then
  echo "Round 4 NOT started: no GEMINI_API_KEY_RESEARCH or GEMINI_API_KEY in ~/.agent-hq.env"; exit 1
fi
python3 "$REPO"/agents/study4/study4.py init >>~/logs/study4-run.log 2>&1 || { echo "Round 4 NOT started: setup failed, see ~/logs/study4-run.log"; exit 1; }
END_EPOCH=$(python3 -c "import json,datetime;s=json.load(open('$R/state.json'))['started'];print(int((datetime.datetime.fromisoformat(s)+datetime.timedelta(hours=48)).timestamp()))")
echo "$END_EPOCH" > "$R/END_EPOCH"
rm -f "$R/FINISHED"
# Cron: a chunk every 20 min (minutes 13/33/53, clear of the other jobs and of round 3's :09/:29/:49) + one finish run at the exact stop time.
RUN="$REPO/scripts/server/run_study4.sh"
FIN=$(date -d "@$END_EPOCH" '+%-M %-H %-d %-m')
{ crontab -l 2>/dev/null | grep -v '# growth-study4'
  echo "13,33,53 * * * * $RUN chunk # growth-study4"
  echo "$FIN * $RUN finish # growth-study4"
} | crontab -
nohup setsid bash "$RUN" chunk >/dev/null 2>&1 &
ENVS=$( set -a; . ~/.agent-hq.env >/dev/null 2>&1; echo "YouTube API: $([ -n "${YOUTUBE_API_KEY:-}" ] && echo on || echo 'off (free yt-dlp search)'), Tavily: $([ -n "${TAVILY_API_KEY:-}" ] && echo on || echo 'off (free search)')" )
echo "Round 4 started $(date -d "@$((END_EPOCH - 172800))" '+%a %b %-d %-I:%M %p') ($KEY Gemini key, $ENVS): first chunk running now, then every 20 min; research stops $(date -d "@$((END_EPOCH - 43200))" '+%a %b %-d %-I:%M %p'), final files by $(date -d "@$END_EPOCH" '+%a %b %-d %-I:%M %p') in ~/growth-research/round4/ + round4.zip."
