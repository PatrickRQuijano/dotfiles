#!/usr/bin/env python3
"""Price watcher: feeds the PRICES card in desktop-widgets.py.

  pricewatch.py check    ask Claude (headless, Sonnet, web search only) for current prices,
                         save them and pop up a notification when a price drops

The watch list is pricewatch.json next to this file. Results and price history are kept in
~/.local/state/pricewatch/. A systemd user timer (pricewatch.timer) runs `check` every 4 hours.
"""
import fcntl
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

CONFIG = Path(__file__).resolve().parent / "pricewatch.json"
STATE_DIR = Path.home() / ".local/state/pricewatch"
RESULTS = STATE_DIR / "results.json"
HISTORY = STATE_DIR / "history.jsonl"
LOG = STATE_DIR / "check.log"
RUNNING = STATE_DIR / "running"
CLAUDE = Path.home() / ".local/bin/claude"

SCHEMA = {
    "type": "object",
    "properties": {
        "offers": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "store": {"type": "string"},
                    "price": {"type": ["number", "null"]},
                    "in_stock": {"type": "boolean"},
                    "url": {"type": "string"},
                    "note": {"type": "string"},
                },
                "required": ["store", "price", "in_stock", "url"],
            },
        }
    },
    "required": ["offers"],
}

PROMPT = """Find the current price of a NEW (not used, not refurbished) "{name}" at these US stores: {stores}.
Also include any other well-known US retailer that sells it new for less.

Rules:
- Use WebSearch to find each store's product page, then WebFetch the page to read the live price and stock.
  If a page can't be fetched, use the best recent price you found and say so in "note".
- Only the exact product (any colour is fine; mention the colour in "note"). Ignore bundles unless that is
  the only listing, and say so in "note".
- price is in US dollars as a number, or null if you couldn't find it. in_stock is false if it's sold out,
  discontinued or only available from a third-party seller you couldn't verify.
- url is the product page. Keep "note" short (under 60 characters).
Return one offer per store."""


def log(msg):
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    with LOG.open("a") as f:
        f.write(f"{datetime.now():%Y-%m-%d %H:%M} {msg}\n")


def load_json(path, default):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return default


def notify(title, body, urgency="normal"):
    subprocess.run(["notify-send", "-a", "Price watch", "-u", urgency, title, body], check=False)


def ask_claude(item):
    prompt = PROMPT.format(name=item["name"], stores=", ".join(item.get("stores", [])))
    cmd = [
        str(CLAUDE), "-p", prompt,
        "--model", "sonnet",
        "--output-format", "json",
        "--json-schema", json.dumps(SCHEMA),
        "--tools", "WebSearch,WebFetch",
        "--allowedTools", "WebSearch,WebFetch",
        "--no-session-persistence",
        # Keep this background run out of the agents/auto-approve widgets.
        "--settings", json.dumps({"disableAllHooks": True}),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=900, cwd=STATE_DIR)
    if proc.returncode != 0:
        raise RuntimeError(f"claude exited {proc.returncode}: {(proc.stderr or proc.stdout)[-300:]}")
    out = json.loads(proc.stdout)
    data = out.get("structured_output")
    if data is None:  # fall back to parsing the text answer
        text = out.get("result", "")
        data = json.loads(text[text.find("{"): text.rfind("}") + 1])
    return [o for o in data.get("offers", []) if o.get("store")]


def best(offers):
    priced = [o for o in offers if o.get("in_stock") and isinstance(o.get("price"), (int, float))]
    return min(priced, key=lambda o: o["price"]) if priced else None


def check():
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    lock = open(STATE_DIR / "lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("A check is already running.")
        return
    config = load_json(CONFIG, {"items": []})
    old = load_json(RESULTS, {}).get("items", {})
    RUNNING.touch()
    new = dict(old)
    try:
        for item in config.get("items", []):
            name = item["name"]
            try:
                offers = ask_claude(item)
            except Exception as e:  # keep the last good result, mark the error
                log(f"{name}: {e}")
                new[name] = {**old.get(name, {}), "error": str(e)[:200]}
                continue
            top = best(offers)
            prev = (old.get(name) or {}).get("best")
            new[name] = {"checked": time.time(), "offers": offers, "best": top, "error": None}
            with HISTORY.open("a") as f:
                f.write(json.dumps({"t": time.time(), "item": name,
                                    "price": top and top["price"], "store": top and top["store"]}) + "\n")
            log(f"{name}: best {top and top['price']} at {top and top['store']}")
            alert(item, top, prev)
        # Drop results for items removed from the watch list.
        names = {i["name"] for i in config.get("items", [])}
        new = {k: v for k, v in new.items() if k in names}
        RESULTS.write_text(json.dumps({"items": new}, indent=2))
    finally:
        RUNNING.unlink(missing_ok=True)
    

def alert(item, top, prev):
    name = item["name"]
    if not top:
        return
    price, store = top["price"], top["store"]
    target = item.get("target")
    if target is not None and price <= target and (not prev or prev["price"] > target):
        notify(f"🎯 {name}: ${price:,.2f}", f"At {store}, at or under your ${target:,.0f} target.", "critical")
    elif prev and price < prev["price"] - 0.5:
        notify(f"📉 {name}: ${price:,.2f}", f"Down from ${prev['price']:,.2f}. Cheapest at {store}.")
    elif not prev:
        notify(f"📷 Watching {name}", f"Best right now: ${price:,.2f} at {store}.", "low")


if __name__ == "__main__":
    if sys.argv[1:] == ["check"]:
        check()
    else:
        print(__doc__)
