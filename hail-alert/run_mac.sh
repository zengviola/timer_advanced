#!/bin/zsh
# Runs hail_alert.py on the Mac mini (launchd agent com.conki.hailalert, every 5 min).
# GitHub's cron only fired every 6–10 hours, far too slow for "rain in 30 minutes".
# The Bark key lives in the login Keychain (service "hail-alert-bark"), never in a file.
DIR=${0:A:h}
STATE_DIR="$HOME/Library/Application Support/hail-alert"
mkdir -p "$STATE_DIR"
key=$(security find-generic-password -s hail-alert-bark -w 2>/dev/null)
if [[ -z $key ]]; then
  echo "$(date '+%F %T') no Bark key in Keychain (service hail-alert-bark); skipping" >&2
  exit 1
fi
cd "$STATE_DIR"
BARK_KEY=$key HAIL_STATE="$STATE_DIR/state.json" exec /usr/bin/python3 -I "$DIR/hail_alert.py" "$@"
