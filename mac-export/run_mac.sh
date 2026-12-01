#!/bin/zsh
# Runs timer_export.py on the Mac mini (launchd agent com.conki.timerexport, every minute).
# The gist token lives in the login Keychain (service "timer-gist-token"), never in a file.
DIR=${0:A:h}
token=$(security find-generic-password -s timer-gist-token -w 2>/dev/null)
if [[ -z $token ]]; then
  echo "$(date '+%F %T') no gist token in Keychain (service timer-gist-token); skipping" >&2
  exit 1
fi
TIMER_GIST_TOKEN=$token exec /usr/bin/python3 -I -X utf8 "$DIR/timer_export.py" "$@"
