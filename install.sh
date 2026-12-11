#!/usr/bin/env bash
# Links every folder in ./config into ~/.config.
# Anything already there (that isn't our symlink) is moved to <name>.backup-<date> first.
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
STAMP="$(date +%F-%H%M%S)"
mkdir -p "$HOME/.config"

for src in "$DIR"/config/*; do
  name="$(basename "$src")"
  dest="$HOME/.config/$name"
  if [ -L "$dest" ] && [ "$(readlink "$dest")" = "$src" ]; then
    echo "✓ $name already linked"; continue
  fi
  if [ -e "$dest" ] || [ -L "$dest" ]; then
    mv "$dest" "$dest.backup-$STAMP"
    echo "↪ backed up existing $name → $name.backup-$STAMP"
  fi
  ln -s "$src" "$dest"
  echo "🔗 linked $name"
done

echo
echo "Login screen theme (needs sudo): ./sddm/install.sh"
echo "Firefox theme: ./firefox/install.sh"
echo "Vesktop (Discord) theme: ./vesktop/install.sh"
