#!/usr/bin/env bash
# Small helpers for the lock screen labels (see hyprlock.conf).
case "$1" in
  greeting)
    h=$(date +%-H)
    if   [ "$h" -lt 5 ];  then g="Up late"
    elif [ "$h" -lt 12 ]; then g="Good morning"
    elif [ "$h" -lt 18 ]; then g="Good afternoon"
    else                       g="Good evening"; fi
    name=$(getent passwd "$USER" | cut -d: -f5 | cut -d, -f1 | awk '{print $1}')
    echo "$g, ${name:-${USER^}}"
    ;;
  song)
    [ "$(playerctl status 2>/dev/null)" = "Playing" ] || exit 0
    s=$(playerctl metadata --format '{{artist}} — {{title}}' 2>/dev/null)
    [ ${#s} -gt 48 ] && s="${s:0:47}…"
    printf '\U000f075a  %s\n' "$s"
    ;;
  battery)
    b=/sys/class/power_supply/BAT0
    [ -r $b/capacity ] || exit 0
    c=$(cat $b/capacity); st=$(cat $b/status)
    if [ "$st" = "Charging" ]; then icon=$'\U000f0084'
    elif [ "$c" -ge 95 ]; then icon=$'\U000f0079'
    else icon=$(printf "\\U$(printf '%08x' $((0xf007a + (c / 10 > 0 ? c / 10 - 1 : 0))))")
    fi
    echo "$icon  $c%"
    ;;
esac
