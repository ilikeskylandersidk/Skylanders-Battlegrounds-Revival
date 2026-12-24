#!/data/data/com.termux/files/usr/bin/bash
# Battlegrounds Manager on an Android phone (Termux): starts it if it isn't running, then shows its
# page in the browser. The Manager is the portal (the game finds it at 127.0.0.1:7777) and starts the
# game itself (untick "Start the game when this opens" if you'd rather not).
# With --game (a reminder's tap), a Manager that is already running brings the game up instead.
cd "$(dirname "$0")/.." || exit 1
touch ~/.battlegrounds_last_played && rm -f ~/.battlegrounds_reminder_sent    # for reminders.sh
if pgrep -f "portal_app.pyw --phone" >/dev/null; then
  if [ "$1" = --game ]; then
    am start -n com.activision.skylanders.bgrnds.revive/com.vvisions.Ignition.IgnitionDownloaderActivity >/dev/null 2>&1
  else
    termux-open-url "$(cat manager_url.txt)"
  fi
else
  termux-wake-lock    # keeps the portal running while you play
  nohup python portal_app.pyw --phone > portal_app.log 2>&1 &
fi
