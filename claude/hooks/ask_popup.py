#!/usr/bin/env python3
"""Ask for a Claude Code permission through a desktop notification.

Used by auto-approve.py when a request needs a human. Shows a pop-up with a short
summary of what Claude wants to do:
    left-click  -> allow
    right-click -> deny
    ignore it   -> after TIMEOUT seconds it closes and the normal prompt waits in the terminal
If the window running that Claude session is the focused one, no pop-up is shown:
you're already looking at the terminal prompt.
"""
import html
import json
import os
import select
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import agents  # noqa: E402

TIMEOUT = 60  # seconds; keep below the hook "timeout" in ~/.claude/settings.json


def _session_window_focused():
    try:
        out = subprocess.run(["hyprctl", "activewindow", "-j"], capture_output=True,
                             text=True, timeout=2).stdout
        return json.loads(out or "{}").get("pid", -1) in agents._ancestors(os.getppid())
    except Exception:
        return False


def ask(data):
    """Return "allow", "deny", or None (= fall back to the normal terminal prompt)."""
    if _session_window_focused():
        return None
    tool = data.get("tool_name", "")
    cwd = data.get("cwd", "")
    head, detail = agents.describe(tool, data.get("tool_input"), cwd)
    project = os.path.basename(cwd.rstrip("/")) or "~"
    title = f"Claude wants to: {agents._short(head, 60)}"
    esc = html.escape
    body = (f"<b>{esc(project)}</b>\n" +
            (f"<tt>{esc(agents._short(detail, 220))}</tt>\n" if detail else "") +
            "\n<i>Left-click: allow · Right-click: deny · Ignore: answer in terminal</i>")

    agents.set_status(data, "waiting", f"Asking: {head}")
    proc = subprocess.Popen(
        ["notify-send", "-a", "Claude Code", "-u", "critical", "-c", "claude.permission",
         "-t", str(TIMEOUT * 1000), "-p", "-w",
         "-A", "default=Allow", "-A", "deny=Deny", title, body],
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)

    note_id, answer, deadline = None, None, time.time() + TIMEOUT
    while time.time() < deadline:
        ready, _, _ = select.select([proc.stdout], [], [], deadline - time.time())
        if not ready:
            break
        line = proc.stdout.readline()
        if not line:  # notification closed without a choice
            break
        line = line.strip()
        if note_id is None and line.isdigit():
            note_id = line
            continue
        answer = line
        break

    if proc.poll() is None:
        proc.kill()
    if answer is None and note_id:
        subprocess.run(["makoctl", "dismiss", "-n", note_id], capture_output=True)
    if answer == "default":
        agents.set_status(data, "working", f"{head}: {detail}" if detail else head)
        return "allow"
    if answer == "deny":
        return "deny"
    return None


if __name__ == "__main__":  # manual test: echo '{"tool_name":"Bash",...}' | ask_popup.py
    print(ask(json.load(sys.stdin)))
