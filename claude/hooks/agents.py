#!/usr/bin/env python3
"""Track every running Claude Code session ("agent") for the top-bar widget.

  agents.py hook     <- Claude Code hook (event JSON on stdin): records what the session is doing
  agents.py waybar   -> JSON for the waybar module (hidden when no agents are open)
  agents.py menu     -> pick an agent in fuzzel and jump to its window

State: one small JSON file per session in ~/.cache/claude-agents/.
Sessions whose Claude process has exited are cleaned up automatically.
"""
import glob
import html
import json
import os
import re
import subprocess
import sys
import time

STATE_DIR = os.path.expanduser("~/.cache/claude-agents")
WAYBAR_SIGNAL = 9  # matches "signal" of custom/agents in the waybar config

ICONS = {"working": "◐", "waiting": "●", "done": "✓", "idle": "○"}
COLORS = {"working": "#8fc8e8", "waiting": "#e8bb66", "done": "#a8d672", "idle": "#7d968b"}
LABELS = {"working": "working", "waiting": "needs you", "done": "finished", "idle": "ready"}


# ---------- describing what Claude is doing, in plain words ----------

def _short(s, n):
    s = " ".join(str(s).split())
    return s if len(s) <= n else s[: n - 1] + "…"


def _rel(path, cwd):
    if path and cwd and path.startswith(cwd.rstrip("/") + "/"):
        return path[len(cwd.rstrip("/")) + 1:]
    return path.replace(os.path.expanduser("~"), "~", 1) if path else ""


def describe(tool, inp, cwd=""):
    """(headline, detail) for a tool call, e.g. ("Run a command", "npm test")."""
    inp = inp or {}
    if tool in ("Bash", "PowerShell"):
        return (inp.get("description") or "Run a command", inp.get("command", ""))
    if tool == "Write":
        return ("Create/overwrite a file", _rel(inp.get("file_path", ""), cwd))
    if tool in ("Edit", "MultiEdit"):
        return ("Edit a file", _rel(inp.get("file_path", ""), cwd))
    if tool == "NotebookEdit":
        return ("Edit a notebook", _rel(inp.get("notebook_path", ""), cwd))
    if tool == "Read":
        return ("Read a file", _rel(inp.get("file_path", ""), cwd))
    if tool in ("Glob", "Grep"):
        return ("Search the code", inp.get("pattern", ""))
    if tool == "WebFetch":
        return ("Open a web page", inp.get("url", ""))
    if tool == "WebSearch":
        return ("Search the web", inp.get("query", ""))
    if tool in ("Agent", "Task"):
        return ("Start a helper agent", inp.get("description", ""))
    m = re.match(r"mcp__(.+?)__(.+)", tool)
    if m:
        return (f"Use {m.group(1).replace('_', ' ')}", m.group(2).replace("_", " "))
    return (tool, "")


# ---------- state files ----------

def _path(session):
    return os.path.join(STATE_DIR, re.sub(r"[^\w.-]", "_", session) + ".json")


def _load(session):
    try:
        with open(_path(session)) as f:
            return json.load(f)
    except Exception:
        return None


def _save(state):
    os.makedirs(STATE_DIR, exist_ok=True)
    tmp = _path(state["session"]) + ".tmp"
    with open(tmp, "w") as f:
        json.dump(state, f)
    os.replace(tmp, _path(state["session"]))


def _poke_waybar():
    subprocess.Popen(["pkill", f"-RTMIN+{WAYBAR_SIGNAL}", "-x", "waybar"],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _ancestors(pid):
    out = []
    while pid > 1 and pid not in out:
        out.append(pid)
        try:
            with open(f"/proc/{pid}/stat") as f:
                pid = int(f.read().rsplit(")", 1)[1].split()[1])
        except Exception:
            break
    return out


def _is_claude(pid):
    try:
        exe = os.readlink(f"/proc/{pid}/exe")
    except OSError:
        return False
    return "/claude/versions/" in exe or exe.endswith("/claude")


def _find_pids():
    """(claude_pid, window_pid) for the session running this hook."""
    chain = _ancestors(os.getppid())
    claude_pid = next((p for p in chain if _is_claude(p)), None)
    win_pid = None
    try:
        clients = json.loads(subprocess.run(["hyprctl", "clients", "-j"], capture_output=True,
                                            text=True, timeout=2).stdout or "[]")
        by_pid = {c["pid"]: c for c in clients}
        win_pid = next((p for p in chain if p in by_pid), None)
    except Exception:
        pass
    return claude_pid, win_pid


def set_status(data, status, activity=None, task=None):
    """Update this session's state (called from hooks)."""
    session = data.get("session_id")
    if not session:
        return
    st = _load(session)
    if st is None:
        claude_pid, win_pid = _find_pids()
        cwd = data.get("cwd") or os.getcwd()
        st = {"session": session, "pid": claude_pid, "win_pid": win_pid, "cwd": cwd,
              "project": os.path.basename(cwd.rstrip("/")) or "~", "task": "",
              "activity": "", "status": "idle", "since": time.time()}
    if st["status"] != status:
        st["since"] = time.time()
    st["status"] = status
    if activity is not None:
        st["activity"] = _short(activity, 90)
    if task is not None:
        st["task"] = _short(task, 80)
    st["updated"] = time.time()
    _save(st)
    _poke_waybar()


def hook():
    try:
        data = json.load(sys.stdin)
    except Exception:
        return
    ev = data.get("hook_event_name", "")
    cwd = data.get("cwd", "")
    if ev == "SessionStart":
        set_status(data, "idle", "Ready for a task")
    elif ev == "UserPromptSubmit":
        prompt = (data.get("prompt") or "").strip().splitlines()
        set_status(data, "working", "Thinking…", task=prompt[0] if prompt else "")
    elif ev == "PreToolUse":
        head, detail = describe(data.get("tool_name", ""), data.get("tool_input"), cwd)
        set_status(data, "working", f"{head}: {detail}" if detail else head)
    elif ev == "PostToolUse":
        st = _load(data.get("session_id", ""))
        if st and st["status"] != "working":  # e.g. just approved a permission
            set_status(data, "working")
    elif ev == "Notification":
        set_status(data, "waiting", data.get("message") or "Waiting for your input")
    elif ev == "Stop":
        set_status(data, "done", "Finished, waiting for your next message")
    elif ev == "SessionEnd":
        try:
            os.remove(_path(data.get("session_id", "")))
        except OSError:
            pass
        _poke_waybar()


# ---------- reading state for the widget ----------

def agents():
    """All live sessions, most urgent first. Removes sessions whose Claude has exited."""
    out = []
    for p in glob.glob(os.path.join(STATE_DIR, "*.json")):
        try:
            with open(p) as f:
                st = json.load(f)
        except Exception:
            continue
        pid = st.get("pid")
        dead = (pid and not os.path.exists(f"/proc/{pid}")) or \
               (not pid and time.time() - st.get("updated", 0) > 6 * 3600)
        if dead:
            try:
                os.remove(p)
            except OSError:
                pass
            continue
        out.append(st)
    order = {"waiting": 0, "working": 1, "done": 2, "idle": 3}
    return sorted(out, key=lambda s: (order.get(s["status"], 9), -s.get("updated", 0)))


def _ago(t):
    s = int(time.time() - t)
    return f"{s}s" if s < 60 else f"{s // 60}m" if s < 3600 else f"{s // 3600}h{(s % 3600) // 60:02d}m"


def waybar():
    live = agents()
    if not live:
        print(json.dumps({"text": "", "tooltip": "", "class": "none"}))
        return
    working = sum(a["status"] == "working" for a in live)
    waiting = sum(a["status"] == "waiting" for a in live)
    text = f"✻ {len(live)}"
    if working:
        text += f"  ◐ {working}"
    if waiting:
        text += f"  ● {waiting}"
    lines = ["<b>Claude agents</b>   <small>click to jump to one</small>", ""]
    for a in live:
        st = a["status"]
        lines.append(f"<span foreground='{COLORS[st]}'>{ICONS[st]}</span> <b>{html.escape(a['project'])}</b>"
                     f"  <span foreground='{COLORS[st]}'>{LABELS[st]}</span>"
                     f" <span foreground='#7d968b'>· {_ago(a['since'])}</span>")
        if a.get("task"):
            lines.append(f"    <span foreground='#a9c2b6'>task:</span> {html.escape(a['task'])}")
        if a.get("activity"):
            lines.append(f"    <span foreground='#a9c2b6'>now:</span>  {html.escape(a['activity'])}")
    cls = "waiting" if waiting else "working" if working else "quiet"
    print(json.dumps({"text": text, "tooltip": "\n".join(lines), "class": cls}))


def menu():
    live = agents()
    if not live:
        subprocess.run(["notify-send", "-a", "Claude Code", "No Claude agents running"])
        return
    rows = [f"{ICONS[a['status']]} {a['project']} · {LABELS[a['status']]} · {a.get('task') or a.get('activity')}"
            for a in live]
    pick = subprocess.run(["fuzzel", "--dmenu", "--index", "--prompt", "Agent ❯ ", "--width", "70"],
                          input="\n".join(rows), capture_output=True, text=True).stdout.strip()
    if not pick.isdigit():
        return
    focus(live[int(pick)])


def focus(a):
    """Jump to the window running agent `a` (also used by the desktop widget)."""
    win = a.get("win_pid")
    if not win:
        return
    clients = json.loads(subprocess.run(["hyprctl", "clients", "-j"], capture_output=True,
                                        text=True).stdout or "[]")
    c = next((c for c in clients if c["pid"] == win), None)
    if c and c["workspace"]["name"].startswith("special:"):
        name = c["workspace"]["name"].split(":", 1)[1]
        mons = json.loads(subprocess.run(["hyprctl", "monitors", "-j"], capture_output=True,
                                         text=True).stdout or "[]")
        if not any(m.get("specialWorkspace", {}).get("name") == c["workspace"]["name"] for m in mons):
            subprocess.run(["hyprctl", "dispatch", f'hl.dsp.workspace.toggle_special("{name}")'])
    subprocess.run(["hyprctl", "dispatch", f'hl.dsp.focus({{ window = "pid:{win}" }})'])


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        {"hook": hook, "waybar": waybar, "menu": menu}[cmd]()
    except KeyError:
        print(__doc__)
    except Exception:
        if cmd == "waybar":
            print(json.dumps({"text": "", "tooltip": ""}))
