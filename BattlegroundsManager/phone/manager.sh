#!/data/data/com.termux/files/usr/bin/bash
# Battlegrounds Manager on an Android phone (Termux): starts it if it isn't running, then shows its
# page in the browser. The Manager is the portal (the game finds it at 127.0.0.1:7777) and starts the
# game itself (untick "Start the game when this opens" if you'd rather not).
cd "$(dirname "$0")/.." || exit 1
if pgrep -f "portal_app.pyw --phone" >/dev/null; then
  termux-open-url "$(cat manager_url.txt)"
else
  termux-wake-lock    # keeps the portal running while you play
  nohup python portal_app.pyw --phone > portal_app.log 2>&1 &
fi
