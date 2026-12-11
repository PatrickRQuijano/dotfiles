#!/usr/bin/env bash
# Checks for system updates at login and shows a pop-up summary if there are any.
# Never installs anything and needs no password: it refreshes a private copy of
# the package lists (like `checkupdates` from pacman-contrib) and asks the AUR via yay.
# (--disable-sandbox: pacman can't switch to its download user without root; this copy
#  is only for comparing versions, real updates still go through yay with the sandbox on.)
# Left-click the pop-up to open a terminal that runs `yay` to install them.
#
# Started from hyprland.lua. Test by hand: ~/.config/hypr/scripts/update-check.sh

DB="$HOME/.cache/update-check/db"
MAX_LINES=8

# Wait for internet (up to 2 minutes), then let the rest of the login settle.
# UPDATE_CHECK_NOW=1 skips the wait (used by the APPS desktop widget's "Check" button).
nm-online -q -t 120 || exit 0
[ -n "$UPDATE_CHECK_NOW" ] || sleep 20

# 1. Official packages: sync a private package database, then compare.
mkdir -p "$DB"
ln -sfn /var/lib/pacman/local "$DB/local"
if fakeroot -- pacman -Sy --disable-sandbox --dbpath "$DB" --logfile /dev/null >/dev/null 2>&1; then
  repo=$(pacman -Qu --dbpath "$DB" 2>/dev/null | grep -v '\[ignored\]')
else
  repo=""
  failed=1
fi

# 2. AUR packages.
aur=$(timeout 60 yay -Qua 2>/dev/null | grep -v '\[ignored\]')

n_repo=$(grep -c . <<<"$repo")
n_aur=$(grep -c . <<<"$aur")
total=$((n_repo + n_aur))

# Save the results for the APPS desktop widget (one "name old -> new" per line).
if [ -z "$failed" ]; then
  { grep . <<<"$repo"; grep . <<<"$aur" | sed 's/$/ (AUR)/'; } > "$HOME/.cache/update-check/pending"
  date +%s > "$HOME/.cache/update-check/checked"
fi

if [ "$total" -eq 0 ]; then
  [ -n "$failed" ] && notify-send -a "Updates" "Couldn't check for updates" \
    "The package server didn't answer. Try again later with: yay"
  exit 0
fi

# Build the summary: "name  old → new", AUR ones marked.
list=$( { grep . <<<"$repo"; grep . <<<"$aur" | sed 's/$/ (AUR)/'; } \
  | awk '{printf "%s  %s → %s%s\n", $1, $2, $4, ($5 ? "  " $5 : "")}')
shown=$(head -n "$MAX_LINES" <<<"$list")
[ "$total" -gt "$MAX_LINES" ] && shown+=$'\n'"…and $((total - MAX_LINES)) more"

notes=""
if grep -qE '^(linux|linux-lts|linux-zen|linux-firmware|intel-ucode|systemd|glibc) ' <<<"$repo"; then
  notes+=$'\n\n'"⚠ Includes core system parts (kernel/systemd): restart after updating."
fi
if grep -qE '^firefox ' <<<"$repo"; then
  notes+=$'\n'"🛡 Includes a Firefox update: install soon, browser fixes are often security fixes."
fi

title="$total update$([ "$total" -gt 1 ] && echo s) available"
[ "$n_aur" -gt 0 ] && title+=" ($n_aur from AUR)"
body="$(sed 's/&/\&amp;/g;s/</\&lt;/g;s/>/\&gt;/g' <<<"$shown")$notes"$'\n\n'"<i>Left-click to install · Right-click to dismiss</i>"

# Wait for a click (up to 10 minutes). "default" = left-click.
action=$(timeout 600 notify-send -a "Updates" -c system.updates -u normal -t 600000 -w \
  -A "default=Install now" "$title" "$body")

if [ "$action" = "default" ]; then
  setsid -f wezterm start --class updater -- \
    bash -c 'yay; echo; read -rp "Finished. Press Enter to close."' >/dev/null 2>&1
fi
