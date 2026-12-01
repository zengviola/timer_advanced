#!/bin/zsh
# One-time setup on the Mac mini: stores the gist token in the Keychain and installs a
# launchd agent that runs run_mac.sh every minute. Safe to re-run (replaces both).
set -e
DIR=${0:A:h}
LABEL=com.conki.timerexport
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
LOG_DIR="$HOME/Library/Logs/timer-export"
mkdir -p "$LOG_DIR" "$HOME/Library/LaunchAgents"
chmod +x "$DIR/run_mac.sh"

# run_mac.sh falls back to git's own GitHub credential in the Keychain, so a separate token
# is only needed if that one ever lacks gist scope (pass --token).
if [[ $1 == --token ]]; then
  echo "粘贴计时器云同步用的 GitHub 令牌（网页 ☁ 设置里填的那个），回车："
  read -rs token
  [[ -n $token ]] || { echo "没有输入令牌"; exit 1; }
  security add-generic-password -U -s timer-gist-token -a timer -w "$token"
fi

cat > "$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key><array><string>$DIR/run_mac.sh</string></array>
  <key>StartInterval</key><integer>60</integer>
  <key>RunAtLoad</key><true/>
  <key>StandardOutPath</key><string>$LOG_DIR/out.log</string>
  <key>StandardErrorPath</key><string>$LOG_DIR/err.log</string>
</dict>
</plist>
EOF
launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$PLIST"
echo "已安装：每分钟检查一次导出请求。日志在 $LOG_DIR"
