#!/usr/bin/env bash
# Growth Architect RESEARCH STUDY, ROUND 3: one chunk (max 3 Gemini calls), run by cron every 20 minutes for 48 hours.
#   run_study3.sh chunk    research chunk (hours 0-36) or write-up chunk (hours 36-48); after hour 48 it finishes instead
#   run_study3.sh finish   build every output from what is saved + round3.zip, then remove the study's cron lines
#   run_study3.sh status   print ~/growth-research/round3/status.md (rewritten now; safe while a chunk runs)
# Free Gemini only (GEMINI_API_KEY_RESEARCH if set, else GEMINI_API_KEY). Zero Claude. Low priority (nice/ionice): the
# video and agent jobs always come first. Its own lock, so two chunks never overlap.
set -u
REPO=~/agent-hq
R=~/growth-research/round3
MODE="${1:-chunk}"
mkdir -p ~/logs "$R"
if [ "$MODE" = status ]; then
  cd "$REPO" && python3 agents/study3/study3.py status
  echo "--- last 5 log lines ---"; tail -n 5 ~/logs/study3.log 2>/dev/null
  exit 0
fi
exec >>~/logs/study3-run.log 2>&1
exec 8>/tmp/growth-study3.lock
if [ "$MODE" = finish ]; then
  flock -w 900 8 || echo "$(date '+%F %T') study3: lock still held after 15 min, finishing anyway"
else
  flock -n 8 || { echo "$(date '+%F %T') study3: previous chunk still running, skipping"; exit 0; }
fi
set -a; . ~/.agent-hq.env; set +a
if [ -n "${GEMINI_API_KEY_RESEARCH:-}" ]; then
  export GEMINI_API_KEY="$GEMINI_API_KEY_RESEARCH" STUDY_KEY_KIND=research
else
  export STUDY_KEY_KIND=shared
fi
export AGENT_JOB=study3
[ -x ~/bounce-venv/bin/yt-dlp ] && export PATH="$HOME/bounce-venv/bin:$PATH"   # free YouTube search fallback
cd "$REPO" || exit 1
nice -n 19 ionice -c3 timeout 1140 python3 agents/study3/study3.py "$MODE"
rc=$?
[ $rc -ne 0 ] && echo "$(date '+%F %T') study3: $MODE exited with code $rc" && echo "$(date '+%F %H:%M') ERROR $MODE exited $rc (see ~/logs/study3-run.log)" >> ~/logs/study3.log
# Over: remove only this study's cron lines. Safety net: also once we're 2 h past the stop time, even if finish failed.
END_EPOCH=$(cat "$R/END_EPOCH" 2>/dev/null || echo 0)
if [ -f "$R/FINISHED" ] || { [ "$END_EPOCH" -gt 0 ] && [ "$(date +%s)" -gt $((END_EPOCH + 7200)) ]; }; then
  crontab -l 2>/dev/null | grep -v '# growth-study3' | crontab -
  echo "$(date '+%F %T') study3: finished, cron lines removed"
fi
exit 0
