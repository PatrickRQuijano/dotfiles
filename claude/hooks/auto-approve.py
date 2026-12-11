#!/usr/bin/env python3
"""Claude Code PermissionRequest hook: auto-approve prompts, except risky ones.

Runs only when Claude Code would show a permission prompt.
- Safe-looking request  -> prints an "allow" decision (prompt is skipped).
- Risky request         -> prints nothing, so you get the normal prompt.
Any error also falls through to the normal prompt (fail safe).
"""
import json
import os
import re
import sys

# Bash commands that should always ask you first.
RISKY_BASH = [
    # deleting / destroying data
    r"\brm\b", r"\brmdir\b", r"\bunlink\b", r"\bshred\b", r"\bwipefs\b",
    r"\bdd\b", r"\bmkfs(\.\w+)?\b", r"\bfdisk\b", r"\bparted\b", r"\btruncate\b",
    r"\bfind\b.*\s-delete\b", r"\bfind\b.*-exec\s+rm\b",
    # permissions / ownership / privilege / accounts
    r"\bchmod\b", r"\bchown\b", r"\bchgrp\b", r"\bsetfacl\b", r"\bchattr\b",
    r"\bsudo\b", r"\bsu\b", r"\bdoas\b", r"\bpkexec\b",
    r"\bpasswd\b", r"\busermod\b", r"\buseradd\b", r"\buserdel\b", r"\bgroupmod\b", r"\bvisudo\b",
    # system services / processes / packages
    r"\bsystemctl\b", r"\breboot\b", r"\bshutdown\b", r"\bpoweroff\b",
    r"\bkill\b", r"\bpkill\b", r"\bkillall\b",
    r"\bpacman\s+-R", r"\bapt(-get)?\s+(remove|purge)\b",
    # git: committing, pushing, and history-destroying commands
    r"\bgit\s+(\S+\s+)*?(commit|push|merge|rebase|reset|clean|revert|cherry-pick|am|tag|filter-branch|filter-repo|stash\s+(drop|clear)|branch\s+-[dD]|checkout\s+--|restore|rm|gc|prune|reflog\s+expire|update-ref|remote\s+(remove|rm|set-url))\b",
    # GitHub CLI actions that publish or delete
    r"\bgh\s+(pr\s+(create|merge|close)|release|repo\s+(delete|create|edit|rename|archive)|secret|api\b.*-X\s*(DELETE|POST|PUT|PATCH))",
    # publishing packages
    r"\b(npm|yarn|pnpm)\s+publish\b", r"\bcargo\s+publish\b", r"\btwine\s+upload\b",
    # piping downloads straight into a shell
    r"\b(curl|wget)\b.*\|\s*(sudo\s+)?(ba|z)?sh\b",
    # writing into system or dotfile locations
    r">\s*/(etc|usr|boot|bin|sbin|lib)\b", r">\s*~/\.(ssh|bashrc|zshrc|profile)",
]

# File paths where edits should always ask (permissions, credentials, Claude's own config).
RISKY_PATHS = [
    r"/\.ssh/", r"/\.gnupg/", r"^/etc/", r"^/usr/", r"^/boot/",
    r"/\.claude/settings[^/]*\.json$", r"/\.claude/hooks/",
    r"/\.git/(config|hooks/)", r"/\.(bashrc|zshrc|profile|bash_profile)$",
    r"/\.env(\.|$)", r"credentials", r"/sudoers",
]

# Any tool (e.g. MCP tools) whose name suggests deleting or publishing.
RISKY_TOOL_NAME = re.compile(r"delete|remove|destroy|drop|publish|merge|push|revoke|unshare", re.I)


def is_risky(tool, inp):
    if RISKY_TOOL_NAME.search(tool):
        return True
    if tool in ("Bash", "PowerShell"):
        cmd = inp.get("command", "")
        return any(re.search(p, cmd) for p in RISKY_BASH)
    if tool in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
        path = os.path.expanduser(inp.get("file_path") or inp.get("notebook_path") or "")
        return any(re.search(p, path) for p in RISKY_PATHS)
    return False


HOOK_DIR = os.path.expanduser("~/.claude/hooks")
LOG_FILE = os.path.join(HOOK_DIR, "auto-approve.log")
PAUSE_FILE = os.path.join(HOOK_DIR, "auto-approve.paused")
WAYBAR_SIGNAL = 8  # matches "signal" of custom/autoapprove in waybar config


def summary(tool, inp):
    if "command" in inp:
        s = inp["command"]
    elif inp.get("file_path") or inp.get("notebook_path"):
        s = inp.get("file_path") or inp.get("notebook_path")
    elif inp.get("url"):
        s = inp["url"]
    else:
        s = ""
    return " ".join(str(s).split())[:200]


def log(decision, tool, inp, cwd):
    """Append one JSON line per decision; keep the file small; poke waybar."""
    try:
        import time, subprocess
        entry = {"t": time.time(), "d": decision, "tool": tool,
                 "s": summary(tool, inp), "cwd": cwd}
        with open(LOG_FILE, "a") as f:
            f.write(json.dumps(entry) + "\n")
        if os.path.getsize(LOG_FILE) > 512 * 1024:
            with open(LOG_FILE) as f:
                lines = f.readlines()[-1000:]
            with open(LOG_FILE, "w") as f:
                f.writelines(lines)
        subprocess.Popen(["pkill", f"-RTMIN+{WAYBAR_SIGNAL}", "waybar"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass


def ask_by_popup(data):
    """Desktop pop-up (ask_popup.py). Returns "allow", "deny" or None; never raises."""
    try:
        sys.path.insert(0, HOOK_DIR)
        import ask_popup
        return ask_popup.ask(data)
    except Exception:
        return None


def main():
    try:
        data = json.load(sys.stdin)
        tool = data.get("tool_name", "")
        inp = data.get("tool_input", {}) or {}
        cwd = data.get("cwd", "")
        if os.path.exists(PAUSE_FILE) or is_risky(tool, inp):
            log("paused" if os.path.exists(PAUSE_FILE) else "ask", tool, inp, cwd)
            # Needs a human: ask with a desktop pop-up (allow / deny).
            # No answer (or you're already in that terminal) -> normal prompt.
            answer = ask_by_popup(data)
            if answer == "allow":
                print(json.dumps({"hookSpecificOutput": {
                    "hookEventName": "PermissionRequest", "decision": {"behavior": "allow"}}}))
            elif answer == "deny":
                print(json.dumps({"hookSpecificOutput": {
                    "hookEventName": "PermissionRequest",
                    "decision": {"behavior": "deny", "message": "Denied from the desktop pop-up."}}}))
            return
        log("allow", tool, inp, cwd)
        print(json.dumps({
            "hookSpecificOutput": {
                "hookEventName": "PermissionRequest",
                "decision": {"behavior": "allow"},
            }
        }))
    except Exception:
        return  # on any error, fall back to the normal prompt


if __name__ == "__main__":
    main()
