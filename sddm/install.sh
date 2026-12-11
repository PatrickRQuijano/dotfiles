#!/usr/bin/env bash
# Installs the "glass" SDDM login theme and makes it the active one. Needs sudo.
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEST=/usr/share/sddm/themes/glass

sudo rm -rf "$DEST"
sudo cp -r "$DIR/glass" "$DEST"
sudo cp "$DIR/../config/hypr/wallpaper.png" "$DEST/background.png"
sudo mkdir -p /etc/sddm.conf.d
printf '[Theme]\nCurrent=glass\n' | sudo tee /etc/sddm.conf.d/10-theme.conf >/dev/null

echo "✓ Installed. You'll see it next time you log out or reboot."
echo "  Preview without logging out:  sddm-greeter-qt6 --test-mode --theme $DEST"
echo "  Undo:  sudo rm /etc/sddm.conf.d/10-theme.conf"
