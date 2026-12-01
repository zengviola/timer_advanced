#!/bin/zsh
# Runs timer_export.py on the Mac mini (launchd agent com.conki.timerexport, every minute).
# The token never lives in a file: it comes from the login Keychain — service
# "timer-gist-token" if install_mac.sh stored one, otherwise the GitHub credential git already
# keeps there (osxkeychain), which has gist scope.
DIR=${0:A:h}
token=$(security find-generic-password -s timer-gist-token -w 2>/dev/null)
[[ -z $token ]] && token=$(printf 'protocol=https\nhost=github.com\n\n' | git credential fill 2>/dev/null | sed -n 's/^password=//p')
if [[ -z $token ]]; then
  echo "$(date '+%F %T') no GitHub token in Keychain; skipping" >&2
  exit 1
fi
# The sync gist (not a secret). Looking it up by description could pick a stray duplicate.
TIMER_GIST_ID=${TIMER_GIST_ID:-9189fa0822456f773a78a56b260924e3} TIMER_GIST_TOKEN=$token \
  exec /usr/bin/python3 -I -X utf8 "$DIR/timer_export.py" "$@"
