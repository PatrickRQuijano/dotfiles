#!/usr/bin/env bash
# Power menu shown by the button at the right end of the bar.
choice=$(printf '%s\n' "Lock" "Log out" "Sleep" "Restart" "Shut down" \
    | fuzzel --dmenu --prompt "Power: " --lines 5 --width 20)

case "$choice" in
    "Lock")      loginctl lock-session ;;
    "Log out")   hyprctl dispatch 'hl.dsp.exit()' ;;
    "Sleep")     systemctl suspend ;;
    "Restart")   systemctl reboot ;;
    "Shut down") systemctl poweroff ;;
esac
