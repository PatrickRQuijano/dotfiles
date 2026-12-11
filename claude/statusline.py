#!/usr/bin/env python3
"""Claude Code status line + data feed for the desktop widget's CLAUDE card.

Claude Code runs this after each reply, passing session info as JSON on stdin
(see https://code.claude.com/docs/en/statusline). It:
  1. saves the plan usage limits (5-hour / weekly) to ~/.cache/claude-usage/limits.json
  2. saves this session's model, context use and cost to ~/.cache/claude-usage/sessions/
  3. prints one short line shown under the Claude Code prompt
"""
import json
import os
import re
import sys
import time

CACHE = os.path.expanduser("~/.cache/claude-usage")


def save(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f)
    os.replace(tmp, path)


def main():
    try:
        d = json.load(sys.stdin)
    except Exception:
        return
    now = time.time()
    limits = d.get("rate_limits") or {}
    if limits.get("five_hour") or limits.get("seven_day"):
        save(os.path.join(CACHE, "limits.json"), {**limits, "updated": now})

    ctx = d.get("context_window") or {}
    model = (d.get("model") or {}).get("display_name") or ""
    sid = d.get("session_id")
    if sid:
        save(os.path.join(CACHE, "sessions", re.sub(r"[^\w.-]", "_", sid) + ".json"), {
            "session": sid,
            "name": d.get("session_name") or "",
            "model": model,
            "context_pct": ctx.get("used_percentage"),
            "context_tokens": ctx.get("total_input_tokens"),
            "cost_usd": (d.get("cost") or {}).get("total_cost_usd"),
            "updated": now,
        })

    parts = [model] if model else []
    if ctx.get("used_percentage") is not None:
        parts.append(f"ctx {ctx['used_percentage']:.0f}%")
    for key, label in (("five_hour", "5h"), ("seven_day", "week")):
        w = limits.get(key)
        if w and w.get("used_percentage") is not None:
            parts.append(f"{label} {w['used_percentage']:.0f}%")
    print(" · ".join(parts))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
