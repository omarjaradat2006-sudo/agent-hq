#!/usr/bin/env bash
# RESEARCH DEPARTMENT (Dec 2026): one study desk per business, weekly report every Sunday by 9 AM. Zero Claude.
# Usage: run_rd.sh chunk <tiktok|bounce|ambient|linkedai>   one small research chunk (no git, no lock)
#        run_rd.sh report <desk|missing>                   write the weekly report (Sunday), then publish it
#        run_rd.sh publish [trading]                         progress + reports + trading lab report into the repo
# Check by hand:  python3 ~/agent-hq/agents/gemini/research_dept.py status
set -u
REPO=~/agent-hq
LOGDIR=~/logs; mkdir -p "$LOGDIR" ~/research-dept
exec >>"$LOGDIR/$(date +%F).log" 2>&1
set -a; . ~/.agent-hq.env; set +a
cd "$REPO" || exit 1
CMD="${1:-}"; ARG="${2:-}"
echo "=== $(date '+%F %T') research-dept $CMD $ARG ==="
case "$CMD" in
  chunk)
    nice -n 10 timeout 1500 python3 agents/gemini/research_dept.py chunk "$ARG" || echo "!! research-dept chunk $ARG failed (next chunk tries something else)"
    exit 0;;
  report)
    nice -n 10 timeout 3000 python3 agents/gemini/research_dept.py report "$ARG" || echo "!! research-dept report $ARG failed (6:30 AM retry pass tries again)";;
  publish) ;;
  *) echo "usage: run_rd.sh chunk|report|publish ..."; exit 1;;
esac
# Save to the repo: one job at a time (same lock as the teams), re-read origin each try so we never overwrite another job.
exec 9>/tmp/agenthq.lock; flock 9
for i in 1 2 3; do
  git fetch -q origin main && git reset -q --hard origin/main
  python3 agents/gemini/research_dept.py publish "$ARG" || break
  git add data/research-dept
  git diff --cached --quiet && { echo "research-dept: nothing new to save"; break; }
  git -c user.name="Agent HQ (server)" -c user.email="openclaw@users.noreply.github.com" commit -qm "Research Department (server): $CMD $ARG"
  git push -q origin HEAD:main && { echo "research-dept: saved"; break; }
  sleep 5
done
