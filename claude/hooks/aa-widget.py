#!/usr/bin/env python3
"""Waybar widget for the Claude Code auto-approve hook.

  aa-widget.py status   -> JSON for waybar (text, tooltip, class)
  aa-widget.py toggle   -> pause / resume auto-approve
  aa-widget.py logs     -> live, coloured log viewer (run in a terminal)
"""
import html
import json
import os
import subprocess
import sys
import time
from datetime import datetime

HOOK_DIR = os.path.expanduser("~/.claude/hooks")
LOG_FILE = os.path.join(HOOK_DIR, "auto-approve.log")
PAUSE_FILE = os.path.join(HOOK_DIR, "auto-approve.paused")
SETTINGS = os.path.expanduser("~/.claude/settings.json")
SIGNAL = 8

ICON_ON, ICON_PAUSED, ICON_OFF = "", "", ""  # shield-halved, pause, ban
COLORS = {"allow": "#a6e3a1", "ask": "#f9e2af", "paused": "#6c7086"}
LABELS = {"allow": "ALLOW ", "ask": "ASK   ", "paused": "PAUSED"}


def hook_installed():
    try:
        with open(SETTINGS) as f:
            hooks = json.load(f).get("hooks", {}).get("PermissionRequest", [])
        return any("auto-approve.py" in h.get("command", "")
                   for m in hooks for h in m.get("hooks", []))
    except Exception:
        return False


def read_log(limit=None):
    try:
        with open(LOG_FILE) as f:
            lines = f.readlines()
    except FileNotFoundError:
        return []
    out = []
    for line in lines[-limit:] if limit else lines:
        try:
            out.append(json.loads(line))
        except ValueError:
            pass
    return out


def status():
    entries = read_log()
    midnight = datetime.now().replace(hour=0, minute=0, second=0).timestamp()
    today = [e for e in entries if e["t"] >= midnight]
    allows = sum(e["d"] == "allow" for e in today)
    asks = sum(e["d"] == "ask" for e in today)

    if not hook_installed():
        state, icon = "off", ICON_OFF
    elif os.path.exists(PAUSE_FILE):
        state, icon = "paused", ICON_PAUSED
    else:
        state, icon = "on", ICON_ON

    classes = [state]
    last = entries[-1] if entries else None
    if last and time.time() - last["t"] < 4:
        classes.append("flash-" + last["d"])  # brief highlight on new activity

    text = f"{icon} {allows}" + (f"   {asks}" if asks else "")  # hand icon for asks

    head = {"on": "Auto-approve <b>ON</b>", "paused": "Auto-approve <b>PAUSED</b>",
            "off": "Auto-approve <b>OFF</b> (hook not in settings.json)"}[state]
    rows = [f"{head}   today: <span color='{COLORS['allow']}'>{allows} allowed</span>, "
            f"<span color='{COLORS['ask']}'>{asks} asked</span>", ""]
    for e in reversed(entries[-12:]):
        ts = datetime.fromtimestamp(e["t"]).strftime("%H:%M:%S")
        what = html.escape(e["s"][:70] or "")
        rows.append(f"<tt>{ts} <span color='{COLORS.get(e['d'], '#cdd6f4')}'>"
                    f"{LABELS.get(e['d'], e['d'])}</span> {html.escape(e['tool'][:14]):<14}</tt> {what}")
    if not entries:
        rows.append("<i>no activity yet</i>")
    rows += ["", "<small>left-click: live log · right-click: pause/resume</small>"]

    print(json.dumps({"text": text, "tooltip": "\n".join(rows),
                      "class": classes, "alt": state}))


def toggle():
    if os.path.exists(PAUSE_FILE):
        os.remove(PAUSE_FILE)
        msg = "Auto-approve resumed"
    else:
        open(PAUSE_FILE, "w").close()
        msg = "Auto-approve paused: every prompt will ask you"
    subprocess.run(["notify-send", "-a", "Claude Code", "-t", "2500", msg])
    subprocess.run(["pkill", f"-RTMIN+{SIGNAL}", "waybar"])


def logs():
    ansi = {"allow": "\033[32m", "ask": "\033[33m", "paused": "\033[90m"}
    reset, dim = "\033[0m", "\033[90m"

    def show(e):
        ts = datetime.fromtimestamp(e["t"]).strftime("%H:%M:%S")
        print(f"{dim}{ts}{reset} {ansi.get(e['d'], '')}{LABELS.get(e['d'], e['d'])}{reset} "
              f"\033[1m{e['tool']}\033[0m  {e['s']}", flush=True)

    print("\033]0;Claude auto-approve log\007\033[1mClaude auto-approve log\033[0m "
          f"{dim}(Ctrl+C to close){reset}\n")
    for e in read_log(40):
        show(e)
    pos = os.path.getsize(LOG_FILE) if os.path.exists(LOG_FILE) else 0
    try:
        while True:
            time.sleep(0.5)
            if not os.path.exists(LOG_FILE):
                continue
            size = os.path.getsize(LOG_FILE)
            if size < pos:  # file was trimmed
                pos = 0
            if size > pos:
                with open(LOG_FILE) as f:
                    f.seek(pos)
                    for line in f:
                        try:
                            show(json.loads(line))
                        except ValueError:
                            pass
                    pos = f.tell()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    {"status": status, "toggle": toggle, "logs": logs}.get(
        sys.argv[1] if len(sys.argv) > 1 else "status", status)()
