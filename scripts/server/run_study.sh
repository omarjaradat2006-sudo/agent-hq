#!/usr/bin/env bash
# Growth Architect RESEARCH STUDY: one chunk (max 3 Gemini calls), run by cron every 20 minutes until Wed Dec 2 8 PM Toronto.
#   run_study.sh chunk    research chunk (before Wed 4 PM) or assembly chunk (4-8 PM); after 8 PM it finishes instead
#   run_study.sh finish   build the final folder + final.zip from whatever is saved, then remove the study's cron lines
#   run_study.sh status   print ~/growth-research/status.md (rewritten now)
# Free Gemini only (GEMINI_API_KEY_RESEARCH if set, else GEMINI_API_KEY). Zero Claude. Low priority (nice/ionice):
# the video and agent jobs always come first. Its own lock, so two study chunks never overlap.
set -u
REPO=~/agent-hq
R=~/growth-research
MODE="${1:-chunk}"
mkdir -p ~/logs "$R"
if [ "$MODE" = status ]; then     # read-only, no lock, no Gemini: safe while a chunk runs
  cd "$REPO" && python3 agents/study/study.py status
  echo "--- last 5 log lines ---"; tail -n 5 ~/logs/study.log 2>/dev/null
  exit 0
fi
exec >>~/logs/study-run.log 2>&1
exec 8>/tmp/growth-study.lock
if [ "$MODE" = finish ]; then
  flock -w 900 8 || echo "$(date '+%F %T') study: lock still held after 15 min, finishing anyway"
else
  flock -n 8 || { echo "$(date '+%F %T') study: previous chunk still running, skipping"; exit 0; }
fi
set -a; . ~/.agent-hq.env; set +a
if [ -n "${GEMINI_API_KEY_RESEARCH:-}" ]; then
  export GEMINI_API_KEY="$GEMINI_API_KEY_RESEARCH" STUDY_KEY_KIND=research
else
  export STUDY_KEY_KIND=shared
fi
export AGENT_JOB=study
[ -x ~/bounce-venv/bin/yt-dlp ] && export PATH="$HOME/bounce-venv/bin:$PATH"   # transcripts (python stays system python3)
cd "$REPO" || exit 1
nice -n 19 ionice -c3 timeout 1140 python3 agents/study/study.py "$MODE"
rc=$?
[ $rc -ne 0 ] && echo "$(date '+%F %T') study: $MODE exited with code $rc" && echo "$(date '+%F %H:%M') ERROR $MODE exited $rc (see ~/logs/study-run.log)" >> ~/logs/study.log
if [ -f "$R/FINISHED" ]; then     # study is over: take its lines out of the crontab, keep everything else
  crontab -l 2>/dev/null | grep -v '# growth-study' | crontab -
  echo "$(date '+%F %T') study: finished, cron lines removed"
fi
exit 0
