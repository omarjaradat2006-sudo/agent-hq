#!/usr/bin/env bash
# Add Gemini keys to ~/.agent-hq.env without them ever showing on screen or in chat.
# Usage: bash ~/agent-hq/scripts/server/add_keys.sh RND OPPS REPOS PROMO
# Each name becomes GEMINI_API_KEY_<NAME>. Just press Enter to skip one. An existing key with that name is replaced.
set -u
F=~/.agent-hq.env; touch "$F"; chmod 600 "$F"
for N in "$@"; do
  V="GEMINI_API_KEY_${N^^}"
  read -rsp "Paste the $V key (hidden, Enter to skip): " K; echo
  [ -z "$K" ] && { echo "  skipped $V"; continue; }
  sed -i "/^$V=/d" "$F" && echo "$V=$K" >> "$F"
  echo "  saved $V (fingerprint key#$(printf %s "$K" | sha1sum | cut -c1-6))"
done
unset K
