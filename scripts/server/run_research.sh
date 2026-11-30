#!/usr/bin/env bash
# All-week research for one team: ONE small chunk (max 2 Gemini calls, Flash-Lite first, the team's OWN key only).
# Usage: run_research.sh <lab|opps|linkedai|tiktok|youtube|repos>
# Saves a note to ~/research/<team>/notes/ on this server. Never touches git, so it doesn't wait for the team lock.
# The team's delivery run (run_team.sh) builds 2-3 ideas from the week's notes. Zero Claude.
# Check by hand:  python3 ~/agent-hq/agents/gemini/research.py status     and     ... research.py usage
set -u
REPO=~/agent-hq
LOGDIR=~/logs; mkdir -p "$LOGDIR" ~/research
exec >>"$LOGDIR/$(date +%F).log" 2>&1
set -a; . ~/.agent-hq.env; set +a
cd "$REPO" || exit 1
echo "=== $(date '+%F %T') research chunk ${1:-?} ==="
timeout 900 python3 agents/gemini/research.py chunk "$1" || echo "!! research chunk $1 failed (next chunk tries something else)"
