#!/usr/bin/env python3
"""Claude Code hook: desktop notification when Claude needs you or has finished.

Wired to the Notification and Stop events in ~/.claude/settings.json.
Stays quiet when the window running this Claude session is the focused one,
so you only hear about it when you've switched to something else.
Never blocks Claude: every error is swallowed and it always exits 0.
"""
import json
import os
import subprocess
import sys


def ancestors(pid):
    """PIDs of this process's parents, up to init."""
    seen = []
    while pid > 1 and pid not in seen:
        seen.append(pid)
        try:
            with open(f"/proc/{pid}/stat") as f:
                pid = int(f.read().rsplit(")", 1)[1].split()[1])
        except (OSError, ValueError, IndexError):
            break
    return seen


def session_window_focused():
    try:
        out = subprocess.run(["hyprctl", "activewindow", "-j"],
                             capture_output=True, text=True, timeout=2).stdout
        active_pid = json.loads(out or "{}").get("pid", -1)
    except Exception:
        return False
    return active_pid in ancestors(os.getppid())


# Only these need you. Others are dropped: "idle_prompt" ("Claude is waiting for your input")
# and the Stop event ("Claude finished"). To get those back, set NOTIFY_WHEN_DONE = True.
NEEDS_YOU = {"permission_prompt", "elicitation_dialog"}
NOTIFY_WHEN_DONE = False


def pending_action(session):
    """What the session is about to do, as recorded by agents.py at PreToolUse."""
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import agents
        act = (agents._load(session) or {}).get("activity", "")
        return "" if act.startswith(("Claude ", "Asking:")) else act
    except Exception:
        return ""


def main():
    try:
        data = json.load(sys.stdin)
    except Exception:
        data = {}

    event = data.get("hook_event_name", "")
    kind = data.get("notification_type", "")
    message = data.get("message") or ""
    if event == "Stop":
        if not NOTIFY_WHEN_DONE:
            return
    elif kind:
        if kind not in NEEDS_YOU:
            return
    elif "permission" not in message.lower():  # older Claude Code without notification_type
        return
    if session_window_focused():
        return

    project = os.path.basename(data.get("cwd") or os.getcwd()) or "~"
    if event == "Stop":
        title, body, urgency = f"Claude finished · {project}", "Ready for your next message.", "normal"
    else:
        title = f"Claude needs you · {project}"
        action = pending_action(data.get("session_id", ""))
        body = message or "Claude needs your approval."
        if action:
            body += f"\n{action}"
        if kind == "permission_prompt":
            body += "\nAnswer in the terminal."
        urgency = "critical"  # stays on screen until clicked (see mako config)

    subprocess.run(["notify-send", "-a", "Claude Code", "-u", urgency, title, body],
                   timeout=5, capture_output=True)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
