#!/usr/bin/env bash
# Runs one Gemini team (or "all") on the Oracle server and saves the result to Agent HQ.
# Usage: run_team.sh <tiktok|youtube|linkedai|promo|growth|upgrades|opps|lab|repos|chief|tiktok-ideas|youtube-ideas|all>
# promo = LinkedAI Promo Studio build (puts the hourly research from run_promo.sh together into promo videos).
# Keys live in ~/.agent-hq.env (chmod 600), never in git.
set -u
REPO=~/agent-hq
LOGDIR=~/logs; mkdir -p "$LOGDIR"
LOG="$LOGDIR/$(date +%F).log"
exec >>"$LOG" 2>&1
exec 9>/tmp/agenthq.lock; flock 9          # one team at a time
set -a; . ~/.agent-hq.env; set +a
cd "$REPO" || exit 1

[ "${1:-}" = all ] && LIST="tiktok youtube linkedai opps lab repos chief" || LIST="$1"
FAILED=""
for TEAM in $LIST; do
  echo "=== $(date '+%F %T') $TEAM ==="
  # Growth Architect is paused while Omar rebuilds it (agents show as recharging on the site).
  case "$TEAM" in growth|upgrades) echo "$TEAM is paused: skipped"; continue;; esac
  git fetch -q origin main && git reset -q --hard origin/main
  export AGENT_JOB="$TEAM"
  case "$TEAM" in
    tiktok) CMD="python3 agents/gemini/tiktok_team.py";;
    promo)  CMD="python3 agents/gemini/promo_studio.py build";;
    *)      CMD="python3 agents/gemini/team.py $TEAM";;
  esac
  # Every team uses its own key (own Google project) first, then the shared key. Research chunks use the same own key.
  case "$TEAM" in
    youtube|youtube-ideas) OWN="${GEMINI_API_KEY_YOUTUBE:-}";;
    tiktok|tiktok-ideas)   OWN="${GEMINI_API_KEY_TIKTOK:-}";;
    promo)    OWN="${GEMINI_API_KEY_PROMO:-}";;
    lab)      OWN="${GEMINI_API_KEY_RND:-}";;
    opps)     OWN="${GEMINI_API_KEY_OPPS:-}";;
    linkedai) OWN="${GEMINI_API_KEY_LINKEDIN:-}";;
    repos)    OWN="${GEMINI_API_KEY_REPOS:-}";;
    *)        OWN="";;
  esac
  KEYS="$GEMINI_API_KEY"
  [ -n "$OWN" ] && [ "$OWN" != "$GEMINI_API_KEY" ] && KEYS="$OWN $GEMINI_API_KEY"
  OK=no
  for K in $KEYS; do
    [ "$K" != "$GEMINI_API_KEY" ] && echo "(using the team's own Gemini key)" || { [ "$KEYS" != "$GEMINI_API_KEY" ] && echo "(falling back to the shared Gemini key)"; }
    if GEMINI_API_KEY="$K" $CMD; then OK=yes; break; fi
  done
  if [ $OK = no ]; then echo "!! $TEAM failed"; FAILED="$FAILED $TEAM"; continue; fi
  SAVED=no
  for i in 1 2 3; do
    git fetch -q origin main && git reset -q --hard origin/main
    python3 agents/gemini/apply_patch.py "$TEAM" || break
    git add data
    if git diff --cached --quiet; then SAVED=yes; break; fi
    git -c user.name="Agent HQ (server)" -c user.email="openclaw@users.noreply.github.com" \
      commit -qm "$TEAM team (Gemini, server): daily work"
    git push -q origin HEAD:main && { SAVED=yes; break; }
    sleep 5
  done
  [ $SAVED = yes ] || { echo "!! $TEAM could not save"; FAILED="$FAILED $TEAM"; }
  if [ "$TEAM" = youtube ] && [ -n "${PEXELS_API_KEY:-}${PIXABAY_API_KEY:-}" ]; then
    git fetch -q origin main && git reset -q --hard origin/main
    python3 collectors/footage.py && python3 collectors/batch_brief.py && git add data/youtube && \
    { git diff --cached --quiet || { git -c user.name="Agent HQ (server)" -c user.email="openclaw@users.noreply.github.com" \
      commit -qm "Footage fetcher (server): clips for today's lineup" && git push -q origin HEAD:main; }; }
  fi
done
echo "=== $(date '+%F %T') done. Failed:${FAILED:- none} ==="
# Both channels' videos depend on the YouTube team's lineup. If it failed (Gemini busy/out of quota), try again later
# instead of losing the day: after 10, 20, 30 and 40 minutes, only before 11 AM (Ambient/Bounce wait for it until noon).
# The retry runs in the background, so this run's lock is released and other teams aren't blocked while it waits.
case " $FAILED " in *" youtube "*)
  N=${YT_RETRY:-0}; WAITS=(10 20 30 40)
  if [ "$N" -lt ${#WAITS[@]} ] && [ "$(date +%H)" -lt 11 ]; then
    W=${WAITS[$N]}
    echo "youtube team will retry in $W min (retry $((N + 1)) of ${#WAITS[@]})"
    nohup bash -c "sleep $((W * 60)); YT_RETRY=$((N + 1)) $REPO/scripts/server/run_team.sh youtube" >/dev/null 2>&1 &
  else
    echo "!! youtube team: no more retries today"
  fi;;
esac
# Gemini use per key for the Schedule tab (no Gemini call; rides along with the next team save)
git fetch -q origin main && git reset -q --hard origin/main && \
python3 agents/gemini/research.py site-usage >/dev/null 2>&1 && git add data/hq/usage.json 2>/dev/null && \
  { git diff --cached --quiet || { git -c user.name="Agent HQ (server)" -c user.email="openclaw@users.noreply.github.com" \
    commit -qm "Gemini usage per key" && git push -q origin HEAD:main; }; }
find "$LOGDIR" -name '*.log' -mtime +30 -delete
[ -z "$FAILED" ]
