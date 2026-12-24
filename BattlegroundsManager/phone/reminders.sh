#!/data/data/com.termux/files/usr/bin/bash
# Battlegrounds reminders (needs the Termux:API app and `pkg install termux-api`).
# The game's own notifications came from Activision's servers, which are gone. This posts two instead:
# after 2 days without playing, and after 7. Nothing more until you play again. Only 10:00 to 21:00.
# "Playing" means opening the Battlegrounds widget or a reminder, or the Manager running when this
# checks (every 3 hours). Opening the game from its own icon without the Manager doesn't count.
#   bash reminders.sh --install    checks every 3 hours, also after a restart
#   bash reminders.sh --remove     stops the checks and takes the reminder away
DIR="$(cd "$(dirname "$0")" && pwd)"
STAMP=~/.battlegrounds_last_played
SENT=~/.battlegrounds_reminder_sent     # the day count of the last reminder posted
JOB=7701

case "$1" in
  --install)
    [ -f "$STAMP" ] || touch "$STAMP"
    termux-job-scheduler --job-id $JOB --script "$DIR/reminders.sh" --period-ms 10800000 --persisted true --network none
    exit ;;
  --remove)
    termux-job-scheduler --cancel --job-id $JOB
    termux-notification-remove battlegrounds
    exit ;;
esac

[ -f "$STAMP" ] || touch "$STAMP"
if pgrep -f "portal_app.pyw --phone" >/dev/null; then touch "$STAMP"; rm -f "$SENT"; exit 0; fi
hour=$(date +%-H)
[ "$hour" -ge 10 ] && [ "$hour" -lt 21 ] || exit 0
days=$(( ($(date +%s) - $(stat -c %Y "$STAMP")) / 86400 ))
sent=$(cat "$SENT" 2>/dev/null || echo 0)

post() {
  termux-notification --id battlegrounds --group battlegrounds --title "$1" --content "$2" \
    --action "bash '$DIR/manager.sh' --game" && echo "$3" > "$SENT"
}
if [ "$days" -ge 7 ] && [ "$sent" -lt 7 ]; then
  post "Skylanders Battlegrounds" "Replay a boss fight for 8 gems, Portal Master. Skylands is waiting!" 7
elif [ "$days" -ge 2 ] && [ "$sent" -lt 2 ]; then
  post "Skylanders Battlegrounds" "Kaos is up to no good! Your Skylanders are ready for battle." 2
fi
