#!/usr/bin/env python3
"""Desktop widgets for Hyprland: system rings (CPU, RAM, battery, temp) + power mode,
and a CLAUDE card (plan usage limits, today's tokens, running agents).

Sits on the desktop (underneath windows), top-right of the screen.
Plain GTK3 + gtk-layer-shell, nothing extra to install.

Where the Claude numbers come from:
  - 5-hour / weekly limits + per-session context: ~/.cache/claude-usage/, written by
    ~/.claude/statusline.py (Claude Code's status line, runs after each reply)
  - today's tokens: Claude Code's conversation logs in ~/.claude/projects/
  - running agents: ~/.claude/hooks/agents.py (fed by Claude Code hooks)

Restart after editing:
    pkill -f '^python3 .*desktop-widgets'; hyprctl dispatch "hl.dsp.exec_cmd('~/.config/hypr/widgets/desktop-widgets.py')"
"""
import datetime
import glob
import html
import importlib.util
import json
import math
import os
import subprocess
import time

import gi

os.environ["GDK_BACKEND"] = "wayland"  # layer-shell only works on Wayland
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("Pango", "1.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk, GtkLayerShell, Pango  # noqa: E402

HOME = os.path.expanduser("~")
CACHE = os.path.join(HOME, ".cache", "desktop-widgets")
CLAUDE_USAGE = os.path.join(HOME, ".cache", "claude-usage")
CLAUDE_LOGS = os.path.join(HOME, ".claude", "projects")
AGENTS_PY = os.path.join(HOME, ".claude", "hooks", "agents.py")
MAX_AGENT_ROWS = 5

RING = 76          # ring diameter in screen points
STROKE = 7
UPDATE_SECONDS = 2

# Highland colours (from the wallpaper), matching the top bar
TEXT, SUBTEXT = "#e8f1ec", "#a9c2b6"
CPU_C, RAM_C, BAT_C, TEMP_C = "#8fc8e8", "#b4a7e5", "#a8d672", "#e8bb66"  # sky, rock lavender, meadow, dragon gold
WARN, CRIT = "#f0a86b", "#ec8a8a"

PROFILES = ["power-saver", "balanced", "performance"]
PROFILE_LABEL = {"power-saver": "Power saver", "balanced": "Balanced", "performance": "Performance"}

CSS = f"""
window {{ background: transparent; }}
.card {{
    background: rgba(20, 32, 27, 0.74);
    border: 1px solid rgba(143, 200, 232, 0.25);
    border-radius: 16px;
    padding: 14px 16px;
}}
.title {{ color: {SUBTEXT}; font-size: 11px; font-weight: bold; letter-spacing: 2px; }}
.value {{ color: {TEXT}; font-size: 15px; font-weight: bold; }}
.name {{ color: {SUBTEXT}; font-size: 9px; letter-spacing: 1px; }}
.dim {{ color: #7d968b; font-size: 10px; }}
button {{
    background: rgba(232, 241, 236, 0.08);
    color: {TEXT};
    border: 1px solid rgba(232, 241, 236, 0.15);
    border-radius: 9px;
    padding: 4px 12px;
    box-shadow: none;
    text-shadow: none;
    -gtk-icon-shadow: none;
    font-size: 11px;
}}
button:hover {{ background: rgba(232, 241, 236, 0.18); }}
button.profile {{ padding: 2px 10px; font-size: 10px; color: {SUBTEXT}; }}
.stat {{ color: {TEXT}; font-size: 13px; font-weight: bold; }}
.statsub {{ color: {SUBTEXT}; font-size: 10px; }}
button.agent {{
    background: rgba(232, 241, 236, 0.04);
    border: 1px solid rgba(232, 241, 236, 0.08);
    border-radius: 10px;
    padding: 5px 9px;
}}
button.agent:hover {{ background: rgba(232, 241, 236, 0.12); }}
.agentname {{ color: {TEXT}; font-size: 11px; }}
.agentnow {{ color: #7d968b; font-size: 9px; }}
* {{ font-family: "JetBrainsMono Nerd Font", sans-serif; }}
"""


# ---------- ring images ----------

def ring_png(color, pct, scale):
    """Render one ring as a PNG (cached on disk) and return its path."""
    pct = max(0, min(100, int(round(pct))))
    path = os.path.join(CACHE, f"{color.strip('#')}-{pct}@{scale}.png")
    if os.path.exists(path):
        return path
    c = RING / 2
    r = (RING - STROKE) / 2
    circ = 2 * math.pi * r
    arc = ""
    if pct > 0:
        arc = (f'<circle cx="{c}" cy="{c}" r="{r}" fill="none" stroke="{color}" '
               f'stroke-width="{STROKE}" stroke-linecap="round" '
               f'stroke-dasharray="{circ * pct / 100:.2f} {circ:.2f}" '
               f'transform="rotate(-90 {c} {c})"/>')
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{RING}" height="{RING}" '
           f'viewBox="0 0 {RING} {RING}">'
           f'<circle cx="{c}" cy="{c}" r="{r}" fill="none" stroke="{TEXT}" '
           f'stroke-opacity="0.12" stroke-width="{STROKE}"/>{arc}</svg>')
    loader = GdkPixbuf.PixbufLoader.new_with_type("svg")
    loader.set_size(RING * scale, RING * scale)
    loader.write(svg.encode())
    loader.close()
    loader.get_pixbuf().savev(path, "png", [], [])
    return path


class Ring(Gtk.Overlay):
    def __init__(self, key, name):
        super().__init__()
        self.key = key
        self.circle = Gtk.Box()
        self.circle.set_name(f"ring-{key}")
        self.circle.set_size_request(RING, RING)
        self.add(self.circle)

        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        inner.set_halign(Gtk.Align.CENTER)
        inner.set_valign(Gtk.Align.CENTER)
        self.value = Gtk.Label(label="–")
        self.value.get_style_context().add_class("value")
        label = Gtk.Label(label=name)
        label.get_style_context().add_class("name")
        inner.pack_start(self.value, False, False, 0)
        inner.pack_start(label, False, False, 0)
        self.add_overlay(inner)
        self.state = None  # (color, pct) currently drawn

    def css(self):
        color, pct = self.state
        one, two = ring_png(color, pct, 1), ring_png(color, pct, 2)
        return (f'#ring-{self.key} {{ background-image: -gtk-scaled(url("file://{one}"), '
                f'url("file://{two}")); background-repeat: no-repeat; '
                f'background-size: {RING}px {RING}px; }}\n')


# ---------- system readings ----------

def find_hwmon(name):
    for d in glob.glob("/sys/class/hwmon/hwmon*"):
        try:
            if open(f"{d}/name").read().strip() == name:
                return d
        except OSError:
            pass
    return None


def read(path, default=""):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return default


class System:
    def __init__(self):
        self.prev = None
        self.coretemp = find_hwmon("coretemp")
        bats = sorted(glob.glob("/sys/class/power_supply/BAT*"))
        self.bat = bats[0] if bats else None

    def cpu(self):
        f = [int(x) for x in read("/proc/stat").splitlines()[0].split()[1:]]
        idle, total = f[3] + f[4], sum(f)
        pct = 0.0
        if self.prev:
            dt, di = total - self.prev[1], idle - self.prev[0]
            pct = 100 * (dt - di) / dt if dt else 0.0
        self.prev = (idle, total)
        return pct

    def ram(self):
        info = {}
        for line in read("/proc/meminfo").splitlines():
            k, v = line.split(":", 1)
            info[k] = int(v.split()[0])
        used = info["MemTotal"] - info["MemAvailable"]
        return 100 * used / info["MemTotal"], used / 1048576, info["MemTotal"] / 1048576

    def battery(self):
        if not self.bat:
            return None, ""
        return int(read(f"{self.bat}/capacity", "0")), read(f"{self.bat}/status")

    def temp(self):
        if not self.coretemp:
            return None
        return int(read(f"{self.coretemp}/temp1_input", "0")) / 1000

    @staticmethod
    def ghz():
        freqs = [int(read(p, "0")) for p in
                 glob.glob("/sys/devices/system/cpu/cpu[0-9]*/cpufreq/scaling_cur_freq")]
        return (sum(freqs) / len(freqs) / 1e6) if freqs else 0


# ---------- Claude readings ----------

def fmt_tokens(n):
    if n >= 1e6:
        return f"{n / 1e6:.1f}M"
    if n >= 1e3:
        return f"{n / 1e3:.0f}k"
    return str(int(n))


def ago(t):
    s = int(time.time() - t)
    return f"{s}s" if s < 60 else f"{s // 60}m" if s < 3600 else f"{s // 3600}h{(s % 3600) // 60:02d}m"


def until(t):
    """'2h 14m' / '3d 4h' until epoch time t."""
    s = max(0, int(t - time.time()))
    if s >= 86400:
        return f"{s // 86400}d {(s % 86400) // 3600}h"
    return f"{s // 3600}h {(s % 3600) // 60:02d}m" if s >= 3600 else f"{s // 60}m"


def load_json(path):
    try:
        with open(path) as f:
            return json.load(f)
    except Exception:
        return None


class TodayTokens:
    """Adds up today's token use from Claude Code's logs (main sessions + helper agents).

    Reads each log only from where it left off last time, so it stays cheap.
    """

    def __init__(self):
        self.reset()

    def reset(self):
        self.day = datetime.date.today()
        self.offsets, self.seen = {}, set()
        self.input = self.cache_write = self.cache_read = self.output = self.replies = 0
        self.by_model = {}

    def scan(self):
        if datetime.date.today() != self.day:
            self.reset()
        midnight = time.mktime(self.day.timetuple())
        for path in glob.glob(os.path.join(CLAUDE_LOGS, "**", "*.jsonl"), recursive=True):
            try:
                st = os.stat(path)
            except OSError:
                continue
            off = self.offsets.get(path, 0)
            if st.st_mtime < midnight or st.st_size == off:
                continue
            if st.st_size < off:  # file was rewritten
                off = 0
            with open(path, "rb") as f:
                f.seek(off)
                data = f.read()
            end = data.rfind(b"\n") + 1  # only whole lines; the rest is still being written
            self.offsets[path] = off + end
            for line in data[:end].splitlines():
                if b'"usage"' in line and b'"assistant"' in line:
                    self.add(line)

    def add(self, line):
        try:
            d = json.loads(line)
        except ValueError:
            return
        if d.get("type") != "assistant":
            return
        m = d.get("message") or {}
        u, model = m.get("usage") or {}, m.get("model") or "?"
        key = m.get("id") or d.get("requestId") or d.get("uuid")
        if not u or model.startswith("<") or key in self.seen:
            return
        try:
            t = datetime.datetime.fromisoformat(d["timestamp"].replace("Z", "+00:00")).astimezone()
        except (KeyError, ValueError):
            return
        if t.date() != self.day:
            return
        self.seen.add(key)
        self.input += u.get("input_tokens") or 0
        self.cache_write += u.get("cache_creation_input_tokens") or 0
        self.cache_read += u.get("cache_read_input_tokens") or 0
        self.output += u.get("output_tokens") or 0
        self.replies += 1
        family, *ver = model.replace("claude-", "").split("-")  # claude-opus-5-5 -> Opus 5.5
        name = f"{family.title()} {'.'.join(ver)}".strip()
        self.by_model[name] = self.by_model.get(name, 0) + 1

    @property
    def total(self):
        """New tokens processed today (cache re-reads are left out: they're cheap and huge)."""
        return self.input + self.cache_write + self.output


def load_agents_module():
    try:
        spec = importlib.util.spec_from_file_location("claude_agents", AGENTS_PY)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    except Exception:
        return None


def limit_window(limits, key):
    """(used %, resets_at) for a rate-limit window, or (None, None) if unknown/expired."""
    w = (limits or {}).get(key) or {}
    pct, reset = w.get("used_percentage"), w.get("resets_at")
    if pct is None:
        return None, None
    if reset and reset < time.time():
        return 0.0, None  # window has reset since Claude last reported
    return float(pct), reset


# ---------- window ----------

class Widgets(Gtk.Window):
    def __init__(self, app):
        super().__init__(application=app)
        self.sys = System()
        self.tick = 0

        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "desktop-widgets")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.BOTTOM)  # under windows
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.TOP, True)
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.RIGHT, True)
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.TOP, 70)
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.RIGHT, 40)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.NONE)

        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        if visual:
            self.set_visual(visual)
        self.set_app_paintable(True)

        base = Gtk.CssProvider()
        base.load_from_data(CSS.encode())
        Gtk.StyleContext.add_provider_for_screen(screen, base, Gtk.STYLE_PROVIDER_PRIORITY_USER)
        self.ring_css = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_screen(screen, self.ring_css, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)

        self.tokens = TodayTokens()
        self.agents_mod = load_agents_module()
        self.agent_key = None

        cards = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        cards.pack_start(self.build_system_card(), False, False, 0)
        cards.pack_start(self.build_claude_card(), False, False, 0)
        self.add(cards)

        self.update()
        GLib.timeout_add_seconds(UPDATE_SECONDS, self.update)

    # --- cards ---

    def card(self, extra_class=None):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        box.get_style_context().add_class("card")
        if extra_class:
            box.get_style_context().add_class(extra_class)
        return box

    def build_system_card(self):
        card = self.card()
        title = Gtk.Label(label="SYSTEM", xalign=0)
        title.get_style_context().add_class("title")
        card.pack_start(title, False, False, 0)

        row = Gtk.Box(spacing=14)
        self.rings = {
            "cpu": Ring("cpu", "CPU"),
            "ram": Ring("ram", "RAM"),
            "bat": Ring("bat", "BATTERY"),
            "temp": Ring("temp", "TEMP"),
        }
        for r in self.rings.values():
            row.pack_start(r, False, False, 0)
        card.pack_start(row, False, False, 0)

        footer = Gtk.Box(spacing=8)
        self.detail = Gtk.Label(xalign=0)
        self.detail.get_style_context().add_class("dim")
        footer.pack_start(self.detail, True, True, 0)
        self.profile_btn = Gtk.Button(label="…")
        self.profile_btn.get_style_context().add_class("profile")
        self.profile_btn.set_tooltip_text("Click to switch power mode")
        self.profile_btn.connect("clicked", self.cycle_profile)
        footer.pack_end(self.profile_btn, False, False, 0)
        card.pack_start(footer, False, False, 0)
        return card

    def build_claude_card(self):
        card = self.card()
        title = Gtk.Label(label="CLAUDE", xalign=0)
        title.get_style_context().add_class("title")
        card.pack_start(title, False, False, 0)

        row = Gtk.Box(spacing=14)
        self.rings["five"] = Ring("five", "5-HOUR")
        self.rings["week"] = Ring("week", "WEEK")
        row.pack_start(self.rings["five"], False, False, 0)
        row.pack_start(self.rings["week"], False, False, 0)

        stats = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        stats.set_valign(Gtk.Align.CENTER)
        self.tok_label = Gtk.Label(label="–", xalign=0)
        self.tok_label.get_style_context().add_class("stat")
        self.tok_sub = Gtk.Label(label="tokens today", xalign=0)
        self.tok_sub.get_style_context().add_class("statsub")
        self.reset_label = Gtk.Label(xalign=0)
        self.reset_label.get_style_context().add_class("dim")
        self.reset_label.set_margin_top(6)
        for w in (self.tok_label, self.tok_sub, self.reset_label):
            stats.pack_start(w, False, False, 0)
        row.pack_start(stats, True, True, 0)
        card.pack_start(row, False, False, 0)

        self.agent_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        card.pack_start(self.agent_box, False, False, 0)
        return card

    # --- updates ---

    def set_ring(self, key, color, pct, text):
        ring = self.rings[key]
        ring.value.set_text(text)
        state = (color, int(round(max(0, min(100, pct)))))
        if state != ring.state:
            ring.state = state
            return True
        return False

    def update(self):
        changed = False
        cpu = self.sys.cpu()
        changed |= self.set_ring("cpu", CRIT if cpu > 85 else CPU_C, cpu, f"{cpu:.0f}%")

        ram, used, total = self.sys.ram()
        changed |= self.set_ring("ram", CRIT if ram > 90 else RAM_C, ram, f"{ram:.0f}%")
        self.rings["ram"].set_tooltip_text(f"{used:.1f} / {total:.1f} GiB used")

        cap, status = self.sys.battery()
        if cap is None:
            changed |= self.set_ring("bat", BAT_C, 0, "–")
        else:
            charging = status in ("Charging", "Full")
            color = BAT_C if charging or cap > 25 else (WARN if cap > 10 else CRIT)
            changed |= self.set_ring("bat", color, cap, f"{'⚡' if charging else ''}{cap}%")
            self.rings["bat"].set_tooltip_text(status)

        t = self.sys.temp()
        if t is None:
            changed |= self.set_ring("temp", TEMP_C, 0, "–")
        else:
            color = CRIT if t >= 85 else (WARN if t >= 70 else BAT_C)
            changed |= self.set_ring("temp", color, t, f"{t:.0f}°")

        changed |= self.update_limits()
        if changed:
            self.ring_css.load_from_data("".join(r.css() for r in self.rings.values()).encode())

        self.detail.set_text(f"{self.sys.ghz():.1f} GHz")
        if self.tick % 5 == 0:
            self.update_profile()
        if self.tick % 15 == 0:  # every 30 s: token logs
            self.update_tokens()
        self.update_agents()
        self.tick += 1
        return True

    # --- Claude ---

    def update_limits(self):
        data = load_json(os.path.join(CLAUDE_USAGE, "limits.json"))
        changed, resets = False, []
        for key, label, base in (("five_hour", "five", CPU_C), ("seven_day", "week", RAM_C)):
            pct, reset = limit_window(data, key)
            ring = self.rings[label]
            if pct is None:
                changed |= self.set_ring(label, base, 0, "–")
                ring.set_tooltip_text("Shows up after Claude's next reply")
                continue
            color = CRIT if pct >= 90 else (WARN if pct >= 75 else base)
            changed |= self.set_ring(label, color, pct, f"{pct:.0f}%")
            name = "5-hour" if key == "five_hour" else "Weekly"
            tip = f"{name} limit: {pct:.0f}% used, {100 - pct:.0f}% left"
            if reset:
                at = time.strftime("%a %-I:%M %p", time.localtime(reset))
                tip += f"\nResets in {until(reset)} ({at})"
                resets.append(f"{'5h' if key == 'five_hour' else 'wk'} ↻ {until(reset)}")
            if data and data.get("updated"):
                tip += f"\nLast reported {ago(data['updated'])} ago"
            ring.set_tooltip_text(tip)
        self.reset_label.set_text("  ".join(resets))
        return changed

    def update_tokens(self):
        t = self.tokens
        try:
            t.scan()
        except Exception:
            return
        self.tok_label.set_text(fmt_tokens(t.total))
        self.tok_sub.set_text(f"tokens today · {t.replies} replies")
        models = "\n".join(f"  {m}: {n} replies" for m, n in
                           sorted(t.by_model.items(), key=lambda x: -x[1]))
        tip = (f"Today so far\n"
               f"  Output (Claude's writing): {fmt_tokens(t.output)}\n"
               f"  New input: {fmt_tokens(t.input + t.cache_write)}\n"
               f"  Re-read from cache: {fmt_tokens(t.cache_read)} (not counted above)\n"
               f"\nBy model\n{models}")
        for w in (self.tok_label, self.tok_sub):
            w.set_tooltip_text(tip)

    def update_agents(self):
        live = []
        if self.agents_mod:
            try:
                live = self.agents_mod.agents()
            except Exception:
                live = []
        info = {}
        for a in live:
            s = load_json(os.path.join(CLAUDE_USAGE, "sessions",
                                       "".join(c if c.isalnum() or c in "._-" else "_"
                                               for c in a["session"]) + ".json"))
            info[a["session"]] = s or {}

        # Only rebuild the rows when something visible changed (avoids flicker).
        key = json.dumps([(a["session"], a["status"], a.get("task"), a.get("activity"),
                           info[a["session"]].get("context_pct"), int(time.time() - a["since"]) // 60)
                          for a in live])
        if key == self.agent_key:
            return
        self.agent_key = key
        for child in self.agent_box.get_children():
            child.destroy()

        mod = self.agents_mod
        if not live:
            empty = Gtk.Label(label="No agents running", xalign=0)
            empty.get_style_context().add_class("dim")
            self.agent_box.pack_start(empty, False, False, 0)
        for a in live[:MAX_AGENT_ROWS]:
            st, s = a["status"], info[a["session"]]
            color = mod.COLORS.get(st, SUBTEXT)
            name = s.get("name") or a.get("project") or "?"
            ctx = s.get("context_pct")
            btn = Gtk.Button()
            btn.get_style_context().add_class("agent")
            btn.set_tooltip_text(
                f"{name}  ({a.get('project')})\n"
                + (f"Task: {a['task']}\n" if a.get("task") else "")
                + (f"Now: {a['activity']}\n" if a.get("activity") else "")
                + (f"Model: {s['model']}\n" if s.get("model") else "")
                + (f"Context: {ctx:.0f}% full\n" if ctx is not None else "")
                + (f"Est. cost (API prices): ${s['cost_usd']:.2f}\n" if s.get("cost_usd") else "")
                + "Click to jump to it")
            btn.connect("clicked", lambda _b, a=a: mod.focus(a))

            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
            top = Gtk.Box(spacing=6)
            head = Gtk.Label(xalign=0)
            head.set_markup(f"<span foreground='{color}'>{mod.ICONS.get(st, '○')}</span> "
                            f"<b>{html.escape(name)}</b>")
            head.set_ellipsize(Pango.EllipsizeMode.END)
            head.get_style_context().add_class("agentname")
            right = Gtk.Label()
            right.set_markup(f"<span foreground='{color}'>{mod.LABELS.get(st, st)}</span>"
                             f" · {ago(a['since'])}" + (f" · {ctx:.0f}%" if ctx is not None else ""))
            right.get_style_context().add_class("agentnow")
            top.pack_start(head, True, True, 0)
            top.pack_end(right, False, False, 0)
            now = Gtk.Label(label=a.get("activity") or a.get("task") or "", xalign=0)
            now.set_ellipsize(Pango.EllipsizeMode.END)
            now.set_max_width_chars(40)
            now.get_style_context().add_class("agentnow")
            box.pack_start(top, False, False, 0)
            box.pack_start(now, False, False, 0)
            btn.add(box)
            self.agent_box.pack_start(btn, False, False, 0)
        if len(live) > MAX_AGENT_ROWS:
            more = Gtk.Label(label=f"+ {len(live) - MAX_AGENT_ROWS} more", xalign=0)
            more.get_style_context().add_class("dim")
            self.agent_box.pack_start(more, False, False, 0)
        self.agent_box.show_all()

    def update_profile(self):
        try:
            p = subprocess.run(["powerprofilesctl", "get"], capture_output=True,
                               text=True, timeout=2).stdout.strip()
        except Exception:
            p = ""
        self.profile = p
        self.profile_btn.set_label(PROFILE_LABEL.get(p, p or "?"))

    def cycle_profile(self, *_):
        cur = getattr(self, "profile", "balanced")
        nxt = PROFILES[(PROFILES.index(cur) + 1) % 3] if cur in PROFILES else "balanced"
        subprocess.run(["powerprofilesctl", "set", nxt], timeout=5)
        self.update_profile()


class App(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="local.patrick.desktopwidgets")
        self.win = None

    def do_activate(self):
        if not self.win:  # second launches just re-use the running copy
            self.win = Widgets(self)
            self.win.show_all()


if __name__ == "__main__":
    os.makedirs(CACHE, exist_ok=True)
    App().run(None)
