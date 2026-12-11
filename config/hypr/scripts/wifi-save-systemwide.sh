#!/usr/bin/env bash
# Makes every saved Wi-Fi network "system-wide": NetworkManager keeps the password
# itself (root-only file in /etc/NetworkManager/system-connections) instead of asking
# nm-applet / the keyring for it. Without this, nm-applet saves new networks
# "for this user only", and since the keyring doesn't persist under Hyprland,
# the password is asked for again after every reboot or sleep.
#
# Runs in the background (started from hyprland.lua) and fixes any Wi-Fi profile
# as soon as it is created or changed. A converted network asks for its password
# one last time; NetworkManager then saves it permanently.

fix_profiles() {
  nmcli -t -f UUID,TYPE connection show | while IFS=: read -r uuid type; do
    [ "$type" = "802-11-wireless" ] || continue

    flags=$(nmcli -g 802-11-wireless-security.psk-flags connection show "$uuid" 2>/dev/null)
    perms=$(nmcli -g connection.permissions connection show "$uuid" 2>/dev/null)

    args=()
    [ -n "$perms" ] && args+=(connection.permissions '')
    # Only touch the password setting if it's "agent-owned" (1); leave
    # "not saved / ask every time" (2) and "not required" (4) alone.
    [ "${flags%% *}" = "1" ] && args+=(802-11-wireless-security.psk-flags 0)
    [ ${#args[@]} -gt 0 ] || continue

    name=$(nmcli -g connection.id connection show "$uuid")
    if nmcli connection modify "$uuid" "${args[@]}"; then
      notify-send -a "Wi-Fi" "Wi-Fi: “$name” saved for all users" \
        "If asked for its password once more, enter it. It will be remembered from then on."
    fi
  done
}

fix_profiles
# Re-check whenever any connection profile is added or edited.
nmcli monitor | while read -r line; do
  case "$line" in
    *"connection profile"*) fix_profiles ;;
  esac
done
