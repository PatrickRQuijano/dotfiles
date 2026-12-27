#!/usr/bin/env bash
# Links the Highland theme into Vesktop's themes folder.
# Then turn it on in Vesktop: Settings > Vencord > Themes (it's already ticked if install.sh did it).
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
THEMES="$HOME/.config/vesktop/themes"
mkdir -p "$THEMES"
ln -sfn "$DIR/highland.theme.css" "$THEMES/highland.theme.css"
echo "🔗 linked highland.theme.css into $THEMES"
ln -sfn "$DIR/vesktop-flags.conf" "$HOME/.config/vesktop-flags.conf"
echo "🔗 linked vesktop-flags.conf into ~/.config (restart Vesktop to use it)"
