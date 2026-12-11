#!/usr/bin/env python3
"""Desktop widgets for Hyprland: system rings (CPU, RAM, battery, temp) + power mode.

Sits on the desktop (underneath windows), top-right of the screen.
Plain GTK3 + gtk-layer-shell, nothing extra to install.

Restart after editing:
    pkill -f '^python3 .*desktop-widgets'; hyprctl dispatch "hl.dsp.exec_cmd('~/.config/hypr/widgets/desktop-widgets.py')"
"""
import glob
import math
import os
import subprocess

import gi

os.environ["GDK_BACKEND"] = "wayland"  # layer-shell only works on Wayland
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk, GtkLayerShell  # noqa: E402

HOME = os.path.expanduser("~")
CACHE = os.path.join(HOME, ".cache", "desktop-widgets")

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

        self.add(self.build_system_card())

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

        if changed:
            self.ring_css.load_from_data("".join(r.css() for r in self.rings.values()).encode())

        self.detail.set_text(f"{self.sys.ghz():.1f} GHz")
        if self.tick % 5 == 0:
            self.update_profile()
        self.tick += 1
        return True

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
