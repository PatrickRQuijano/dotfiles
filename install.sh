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

# Claude Code: hooks, status line and settings (only these; ~/.claude also holds
# your login and conversation history, which stay out of this repo).
mkdir -p "$HOME/.claude"
for name in hooks statusline.py settings.json; do
  src="$DIR/claude/$name"
  dest="$HOME/.claude/$name"
  if [ -L "$dest" ] && [ "$(readlink "$dest")" = "$src" ]; then
    echo "✓ claude/$name already linked"; continue
  fi
  if [ -e "$dest" ] || [ -L "$dest" ]; then
    mv "$dest" "$dest.backup-$STAMP"
    echo "↪ backed up existing ~/.claude/$name → $name.backup-$STAMP"
  fi
  ln -s "$src" "$dest"
  echo "🔗 linked claude/$name"
done

echo
echo "Login screen theme (needs sudo): ./sddm/install.sh"
echo "Firefox theme: ./firefox/install.sh"
echo "Vesktop (Discord) theme: ./vesktop/install.sh"
