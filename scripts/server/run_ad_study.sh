#!/usr/bin/env bash
# DAILY META AD STUDY for Growth Architect (Dec 2026). Meta Ad Library API + free Gemini (max 20 calls a day), zero Claude.
#   run_ad_study.sh daily      4:23 AM: pull, check, score, break down new winners (agents/gemini/ad_study.py)
#   run_ad_study.sh formulas   Sunday 5:23 AM: ~/ad-study/formulas.md
#   run_ad_study.sh status     print ~/ad-study/status.md (no API, no Gemini)
# Files stay in ~/ad-study/ on the server; only status + formulas are copied to data/research-dept/ad-study/ for the site card.
set -u
REPO=~/agent-hq
MODE="${1:-status}"
mkdir -p ~/logs ~/ad-study
if [ "$MODE" = status ]; then
  cd "$REPO" && python3 agents/gemini/ad_study.py status; exit 0
fi
exec >>~/logs/ad-study.log 2>&1
exec 8>/tmp/ad-study.lock
flock -n 8 || { echo "$(date '+%F %T') ad-study: previous run still going, skipping"; exit 0; }
set -a; . ~/.agent-hq.env; set +a
cd "$REPO" || exit 1
echo "=== $(date '+%F %T') ad-study $MODE ==="
nice -n 15 timeout 3300 python3 agents/gemini/ad_study.py "$MODE" || echo "$(date '+%F %T') !! ad-study $MODE exited with an error (progress is saved; see above)"
# card on the Research Department floor: same repo lock as the teams, re-read origin each try
exec 9>/tmp/agenthq.lock; flock 9
for i in 1 2 3; do
  git fetch -q origin main && git reset -q --hard origin/main
  python3 agents/gemini/ad_study.py publish || break
  git add data/research-dept/ad-study
  git diff --cached --quiet && { echo "ad-study: nothing new to save"; break; }
  git -c user.name="Agent HQ (server)" -c user.email="openclaw@users.noreply.github.com" commit -qm "Ad study (server): $MODE"
  git push -q origin HEAD:main && { echo "ad-study: saved to the site"; break; }
  sleep 5
done
