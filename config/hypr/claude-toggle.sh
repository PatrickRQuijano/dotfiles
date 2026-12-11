#!/usr/bin/env bash
# Show/hide a Claude Code terminal as a drop-down scratchpad.
# First press opens it; later presses hide/show the same session.

CLASS="claude-code"

if hyprctl clients -j | grep -q "\"class\": \"$CLASS\""; then
    hyprctl dispatch 'hl.dsp.workspace.toggle_special("claude")' >/dev/null
else
    # Open the special workspace first so the new window lands there
    hyprctl dispatch 'hl.dsp.workspace.toggle_special("claude")' >/dev/null
    setsid wezterm start --always-new-process --class "$CLASS" --cwd "$HOME" \
        -- bash -lc '$HOME/.local/bin/claude; exec bash' >/dev/null 2>&1 &
fi
