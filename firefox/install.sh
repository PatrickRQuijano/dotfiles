#!/usr/bin/env bash
# Links the Highland Firefox theme (chrome/ and user.js) into the Firefox profile you normally use.
# Anything already there is moved to <name>.backup-<date> first. Restart Firefox afterwards.
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FF="$HOME/.mozilla/firefox"
STAMP="$(date +%F-%H%M%S)"

# The profile Firefox actually opens is the "Default=" line of the [Install...] section
PROFILE="$(awk -F= '/^\[Install/{f=1;next} /^\[/{f=0} f && $1=="Default"{print $2; exit}' "$FF/profiles.ini")"
[ -n "$PROFILE" ] && [ -d "$FF/$PROFILE" ] || { echo "Couldn't find your Firefox profile in $FF/profiles.ini"; exit 1; }
echo "Firefox profile: $PROFILE"

for name in chrome user.js; do
  src="$DIR/$name"; dest="$FF/$PROFILE/$name"
  if [ -L "$dest" ] && [ "$(readlink "$dest")" = "$src" ]; then echo "✓ $name already linked"; continue; fi
  if [ -e "$dest" ] || [ -L "$dest" ]; then mv "$dest" "$dest.backup-$STAMP"; echo "↪ backed up existing $name"; fi
  ln -s "$src" "$dest"; echo "🔗 linked $name"
done
echo "Restart Firefox to see the theme."
