#!/usr/bin/env python3
"""The desktop "shell": a rounded frame around the screen, plus a tabbed panel that drops
down from the top edge (Dashboard, Media, Performance, Claude, Prices, Apps).

Open the panel:  push the mouse against the middle of the top edge, press SUPER + D,
                 or click the icon at the top of the left bar.
Close it:        move the mouse out of it, or SUPER + D again.

The left bar itself is Waybar (~/.config/waybar). The readings (CPU, Claude limits, prices,
packages) come from desktop-widgets.py next to this file, which must stay here.
While the panel is closed almost nothing runs, so it's light on the laptop.

From a script:   gapplication action local.patrick.shell toggle
                 gapplication action local.patrick.shell open "'claude'"
"""
import datetime
import importlib.util
import math
import os
import subprocess
import time
import urllib.parse

HERE = os.path.dirname(os.path.realpath(__file__))
_spec = importlib.util.spec_from_file_location("desktop_widgets", os.path.join(HERE, "desktop-widgets.py"))
dw = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(dw)  # also selects the GTK versions
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, GtkLayerShell, Pango  # noqa: E402

# ---------- sizes and colours (keep BG, BAR and FRAME in step with waybar/style.css) ----------

BG = "#14201b"
BAR = 46            # width of the left bar
FRAME = 8           # thickness of the frame on the other three sides
CORNER = 18         # roundness of the frame's inner corners
PANEL_WIDTH = 860
HOVER_WIDTH = 560   # how much of the top edge opens the panel
OPEN_DELAY, CLOSE_DELAY = 160, 450  # milliseconds

TEXT, SUBTEXT, ACCENT, WARN, CRIT = dw.TEXT, dw.SUBTEXT, "#b4a7e5", dw.WARN, dw.CRIT
ACCENT2 = "#dcd6f5"  # paler lavender for the second arc

TABS = [("dashboard", "\U000f056e", "Dashboard"), ("media", "\U000f075a", "Media"),
        ("performance", "\U000f04c5", "Performance"), ("claude", "\u273b", "Claude"),
        ("prices", "\U000f04f9", "Prices"), ("apps", "\U000f003b", "Apps")]

CSS = dw.CSS + f"""
* {{ font-family: "Roboto", "JetBrainsMono Nerd Font", sans-serif; }}
.icon {{ font-family: "JetBrainsMono Nerd Font"; }}
.hole {{ border-radius: {CORNER}px; box-shadow: 0 0 0 60px {BG}; }}
.panel {{ background: {BG}; border-radius: 0 0 24px 24px; padding: 6px 22px 20px 22px; }}

button.tab {{ background: transparent; border: none; border-radius: 12px; padding: 7px 4px 5px 4px; color: {SUBTEXT}; }}
button.tab:hover {{ background: rgba(232, 241, 236, 0.06); }}
button.tab .icon {{ font-size: 20px; }}
button.tab .tabname {{ font-size: 13px; }}
button.tab.active {{ color: {ACCENT}; }}
.mark {{ background: transparent; min-height: 3px; border-radius: 3px 3px 0 0; }}
.mark.active {{ background: {ACCENT}; }}
.line {{ background: rgba(232, 241, 236, 0.14); min-height: 1px; }}

.tile {{ background: rgba(232, 241, 236, 0.045); border-radius: 16px; padding: 14px 16px; }}
button.tile {{ border: none; }}
button.tile:hover {{ background: rgba(180, 167, 229, 0.14); }}
.tile .icon {{ color: {ACCENT}; font-size: 20px; }}
.tilename {{ color: {SUBTEXT}; font-size: 12px; }}
.tilevalue {{ color: {TEXT}; font-size: 14px; }}
.clock {{ color: {ACCENT}; font-size: 60px; font-weight: 300; }}
.date {{ color: {TEXT}; font-size: 16px; }}
.big {{ color: {TEXT}; font-size: 30px; }}
.huge {{ color: {TEXT}; font-size: 38px; }}
.ringname {{ color: {SUBTEXT}; font-size: 14px; }}
.side {{ color: {TEXT}; font-size: 15px; }}
.sidename {{ color: {SUBTEXT}; font-size: 12px; }}
.heading {{ color: {TEXT}; font-size: 16px; }}
.song {{ color: {TEXT}; font-size: 22px; }}
.art {{ background-color: rgba(180, 167, 229, 0.12); border-radius: 18px; background-size: cover; background-position: center; }}
.art .icon {{ color: {ACCENT}; font-size: 56px; }}
button.round {{ border-radius: 26px; min-width: 50px; min-height: 50px; padding: 0; border: none; }}
button.round .icon {{ font-size: 22px; }}
button.play {{ background: {ACCENT}; color: {BG}; }}
button.play:hover {{ background: {ACCENT2}; }}
progressbar trough {{ background: rgba(232, 241, 236, 0.12); border: none; border-radius: 3px; min-height: 6px; }}
progressbar progress {{ background: {ACCENT}; border: none; border-radius: 3px; min-height: 6px; }}
calendar {{ background: transparent; color: {TEXT}; border: none; font-size: 13px; padding: 2px; }}
calendar:selected {{ background: {ACCENT}; color: {BG}; border-radius: 9px; }}
calendar:indeterminate {{ color: #4d665b; }}
calendar.header, calendar.button {{ background: transparent; border: none; color: {SUBTEXT}; }}
calendar.highlight {{ color: {ACCENT}; }}

.dim {{ font-size: 12px; }}
.agentname, .price {{ font-size: 13px; }}
.agentnow {{ font-size: 11px; }}
.stat, .bignum {{ font-size: 22px; font-weight: normal; }}
.statsub, .ok, .pending {{ font-size: 12px; }}
button.profile {{ font-size: 12px; padding: 5px 14px; border-radius: 14px; color: {ACCENT}; border: none;
                  background: rgba(180, 167, 229, 0.14); }}
button.profile:hover {{ background: rgba(180, 167, 229, 0.26); }}
button.agent {{ border: none; border-radius: 12px; padding: 8px 12px; }}
"""


def svg_png(name, svg, size, scale):
    """Draw an SVG to a PNG in the cache folder (once) and return its path."""
    path = os.path.join(dw.CACHE, f"{name}@{scale}.png")
    if not os.path.exists(path):
        loader = GdkPixbuf.PixbufLoader.new_with_type("svg")
        loader.set_size(size * scale, size * scale)
        loader.write((f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
                      f'viewBox="0 0 {size} {size}">{svg}</svg>').encode())
        loader.close()
        loader.get_pixbuf().savev(path, "png", [], [])
    return path


def css_image(name, svg, size):
    """The same drawing as a CSS image, sharp on normal and scaled screens."""
    one, two = (svg_png(name, svg, size, s) for s in (1, 2))
    return f'-gtk-scaled(url("file://{one}"), url("file://{two}"))'


def label(text="", cls=None, xalign=0.5, ellipsize=False, wrap=0):
    w = Gtk.Label(label=text, xalign=xalign)
    for c in (cls or "").split():
        w.get_style_context().add_class(c)
    if ellipsize:
        w.set_ellipsize(Pango.EllipsizeMode.END)
    if wrap:
        w.set_line_wrap(True)
        w.set_max_width_chars(wrap)
    return w


def vbox(*children, spacing=0):
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=spacing)
    for c in children:
        box.pack_start(c, False, False, 0)
    return box


def set_class(widget, name, on):
    ctx = widget.get_style_context()
    ctx.add_class(name) if on else ctx.remove_class(name)


# ---------- gauges ----------

# Angles in degrees, clockwise from 3 o'clock: (start, length)
MAIN_ARC, SIDE_ARC = (42, 176), (232, 128)


def arc_image(size, stroke, arc, color, pct):
    """One arc of a gauge: dim track + coloured part."""
    c, r = size / 2, (size - stroke) / 2

    def d(length):
        a, b = math.radians(arc[0]), math.radians(arc[0] + length)
        return (f"M {c + r * math.cos(a):.2f} {c + r * math.sin(a):.2f} "
                f"A {r} {r} 0 0 1 {c + r * math.cos(b):.2f} {c + r * math.sin(b):.2f}")
    style = f'fill="none" stroke-width="{stroke}" stroke-linecap="round"'
    svg = f'<path d="{d(arc[1])}" {style} stroke="{ACCENT}" stroke-opacity="0.22"/>'
    if pct > 0:
        svg += f'<path d="{d(arc[1] * pct / 100)}" {style} stroke="{color}"/>'
    return css_image(f"arc-{size}-{arc[0]}-{color.strip('#')}-{pct}", svg, size)


class Gauge(Gtk.Fixed):
    """Two arcs: the main reading (number in the middle) and a second one (text on the right)."""

    def __init__(self, size, name, side_name, big=False):
        super().__init__()
        self.size, self.stroke, self.state = size, 11 if big else 9, None
        ring = Gtk.Overlay()
        ring.set_size_request(size, size)
        self.face = Gtk.Box()
        self.face.set_name(f"gauge{id(self)}")
        self.css = Gtk.CssProvider()
        self.face.get_style_context().add_provider(self.css, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
        ring.add(self.face)
        self.value = label("–", "huge" if big else "big")
        middle = vbox(self.value, label(name, "ringname"))
        middle.set_halign(Gtk.Align.CENTER)
        middle.set_valign(Gtk.Align.CENTER)
        ring.add_overlay(middle)
        self.put(ring, 0, 0)
        self.side = label("–", "side")
        side = vbox(self.side, label(side_name, "sidename"))
        side.set_size_request(76, -1)
        self.put(side, size - 44, size // 2 + 12)

    def set(self, pct, text, side_pct, side_text, warn=(101, 101), side_warn=(101, 101)):
        def pick(p, levels, base):
            return CRIT if p >= levels[1] else WARN if p >= levels[0] else base
        pct, side_pct = (int(round(max(0, min(100, p or 0)))) for p in (pct, side_pct))
        self.value.set_text(text)
        self.side.set_text(side_text)
        state = (pick(pct, warn, ACCENT), pct, pick(side_pct, side_warn, ACCENT2), side_pct)
        if state == self.state:
            return
        self.state = state
        images = [arc_image(self.size, self.stroke, MAIN_ARC, *state[:2]),
                  arc_image(self.size, self.stroke, SIDE_ARC, *state[2:])]
        self.css.load_from_data(
            (f'* {{ background-image: {", ".join(images)}; background-repeat: no-repeat; '
             f'background-size: {self.size}px {self.size}px; }}').encode())


# ---------- windows ----------

def layer_window(win, name, layer, edges, exclusive=0):
    GtkLayerShell.init_for_window(win)
    GtkLayerShell.set_namespace(win, name)
    GtkLayerShell.set_layer(win, layer)
    for e in edges:
        GtkLayerShell.set_anchor(win, e, True)
    GtkLayerShell.set_exclusive_zone(win, exclusive)
    GtkLayerShell.set_keyboard_mode(win, GtkLayerShell.KeyboardMode.NONE)
    visual = win.get_screen().get_rgba_visual()
    if visual:
        win.set_visual(visual)
    win.set_app_paintable(True)


EDGE = GtkLayerShell.Edge


class Frame(Gtk.Window):
    """The border around the screen. Under all windows, so it never blocks a click."""

    def __init__(self, app):
        super().__init__(application=app)
        layer_window(self, "shell-frame", GtkLayerShell.Layer.BOTTOM,
                     (EDGE.TOP, EDGE.BOTTOM, EDGE.LEFT, EDGE.RIGHT), exclusive=-1)
        hole = Gtk.Box()
        hole.get_style_context().add_class("hole")
        hole.set_margin_start(BAR)
        hole.set_margin_end(FRAME)
        hole.set_margin_top(FRAME)
        hole.set_margin_bottom(FRAME)
        self.add(hole)


class HoverStrip(Gtk.Window):
    """Invisible strip along the top edge that opens the panel."""

    def __init__(self, app, panel):
        super().__init__(application=app)
        layer_window(self, "shell-hover", GtkLayerShell.Layer.TOP, (EDGE.TOP,))
        box = Gtk.EventBox()
        box.set_size_request(HOVER_WIDTH, FRAME - 2)
        self.add(box)
        self.timer = None
        self.panel = panel
        self.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.connect("enter-notify-event", self.enter)
        self.connect("leave-notify-event", self.leave)

    def enter(self, _w, _e):
        if not self.timer:
            self.timer = GLib.timeout_add(OPEN_DELAY, self.fire)

    def leave(self, _w, e):
        if self.timer and e.detail != Gdk.NotifyType.INFERIOR:
            GLib.source_remove(self.timer)
            self.timer = None

    def fire(self):
        self.timer = None
        self.panel.open()
        return False


class AppsPage(Gtk.Box):
    """The APPS card from desktop-widgets.py, laid out wide with the list always open."""
    refresh, rebuild = dw.AppsWindow.refresh, dw.AppsWindow.rebuild
    app_row, check_now = dw.AppsWindow.app_row, dw.AppsWindow.check_now
    _mtime = staticmethod(dw.AppsWindow._mtime)

    def __init__(self, panel):
        super().__init__(spacing=24)
        self.panel = panel
        self.stamp = self.checking_since = None
        self.stat = {}
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        left.set_size_request(230, -1)
        for key, name, tip in (("total", "packages", "Everything installed, including libraries"),
                               ("explicit", "installed by you", "Packages you chose to install"),
                               ("aur", "from AUR", "Community-built packages (updated with yay)")):
            self.stat[key] = label("–", "bignum", 0)
            box = vbox(self.stat[key], label(name, "statsub", 0))
            box.set_tooltip_text(tip)
            left.pack_start(box, False, False, 0)
        self.status = label("", None, 0, wrap=30)
        self.last = label("", "dim", 0, wrap=30)
        left.pack_start(vbox(self.status, self.last, spacing=4), False, False, 0)
        self.check_btn = Gtk.Button(label="Check updates")
        self.check_btn.get_style_context().add_class("profile")
        self.check_btn.set_halign(Gtk.Align.START)
        self.check_btn.set_tooltip_text("Look for updates now (doesn't install anything)")
        self.check_btn.connect("clicked", self.check_now)
        left.pack_start(self.check_btn, False, False, 0)
        self.pack_start(left, False, False, 0)

        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.toggle_btn = label("Apps", "heading", 0)  # rebuild() puts the hidden-tools tip on it
        right.pack_start(self.toggle_btn, False, False, 0)
        self.list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroller.set_size_request(-1, 320)
        scroller.add(self.list)
        right.pack_start(scroller, True, True, 0)
        self.pack_start(right, True, True, 0)
        self.refresh()
        GLib.timeout_add_seconds(5, self.refresh)

    def update_toggle(self):
        self.toggle_btn.set_text(f"{self.n_apps} apps")

    def launch(self, app):
        dw.AppsWindow.launch(app)
        self.panel.close_panel()


class Panel(dw.Widgets):
    """The drop-down. Inherits the agents / tokens / prices / power-mode logic from Widgets."""

    def __init__(self, app):
        Gtk.Window.__init__(self, application=app)
        layer_window(self, "shell-panel", GtkLayerShell.Layer.TOP, (EDGE.TOP,))
        provider = Gtk.CssProvider()
        fillets = ""  # the inward curves where the panel meets the frame
        for side, x in (("l", CORNER), ("r", 0)):
            shape = (f'<path fill="{BG}" d="M {CORNER - x} 0 H {x} V {CORNER} '
                     f'A {CORNER} {CORNER} 0 0 {0 if side == "l" else 1} {CORNER - x} 0 Z"/>')
            fillets += (f".fillet-{side} {{ background-image: {css_image(f'fillet-{side}-{CORNER}', shape, CORNER)}; "
                        f"background-size: {CORNER}px {CORNER}px; }}\n")
        provider.load_from_data((CSS + fillets).encode())
        Gtk.StyleContext.add_provider_for_screen(self.get_screen(), provider, Gtk.STYLE_PROVIDER_PRIORITY_USER)

        self.sys = dw.System()
        self.tokens = dw.TodayTokens()
        self.agents_mod = dw.load_agents_module()
        self.agent_key = self.price_key = self.close_timer = self.art = None
        self.profile, self.tick, self.tab = "", 0, "dashboard"

        self.stack = Gtk.Stack()
        self.stack.set_vhomogeneous(False)
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_transition_duration(140)
        self.tab_widgets = {}
        tabs = Gtk.Box(homogeneous=True, spacing=4)
        for key, icon, name in TABS:
            btn = Gtk.Button()
            btn.get_style_context().add_class("tab")
            btn.add(vbox(label(icon, "icon"), label(name, "tabname"), spacing=1))
            btn.connect("clicked", lambda _b, k=key: self.show_tab(k))
            mark = Gtk.Box()
            mark.get_style_context().add_class("mark")
            mark.set_margin_start(24)
            mark.set_margin_end(24)
            tabs.pack_start(vbox(btn, mark, spacing=2), True, True, 0)
            self.tab_widgets[key] = (btn, mark)
            page = getattr(self, f"build_{key}")()
            page.set_margin_top(20)
            self.stack.add_named(page, key)
        line = Gtk.Box()
        line.get_style_context().add_class("line")

        body = vbox(tabs, line, self.stack)
        body.get_style_context().add_class("panel")
        body.set_size_request(PANEL_WIDTH, -1)
        outer = Gtk.Box()
        for side, w in (("l", None), ("", body), ("r", None)):
            if w is None:  # the curved bits where the panel meets the frame
                w = Gtk.Box()
                w.set_size_request(CORNER, CORNER)
                w.set_valign(Gtk.Align.START)
                w.set_margin_top(FRAME)
                w.get_style_context().add_class(f"fillet-{side}")
            outer.pack_start(w, side == "", side == "", 0)
        self.add(outer)
        outer.show_all()

        self.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.connect("enter-notify-event", lambda *_: self.cancel_close())
        self.connect("leave-notify-event", self.on_leave)
        self.show_tab("dashboard")
        self.update_tokens()
        GLib.timeout_add_seconds(2, self.on_timer)
        GLib.timeout_add_seconds(1, self.on_second)

    # --- opening and closing ---

    def open(self, tab=None):
        self.cancel_close()
        if tab in self.tab_widgets:
            self.show_tab(tab)
        if not self.get_visible():
            self.tick = 0
            self.show()
            self.update()
            self.update_media()

    def close_panel(self):
        self.cancel_close()
        self.hide()

    def toggle(self):
        self.close_panel() if self.get_visible() else self.open()

    def cancel_close(self):
        if self.close_timer:
            GLib.source_remove(self.close_timer)
            self.close_timer = None

    def on_leave(self, _w, e):
        if e.detail == Gdk.NotifyType.INFERIOR or self.close_timer:
            return

        def done():
            self.close_timer = None
            self.hide()
            return False
        self.close_timer = GLib.timeout_add(CLOSE_DELAY, done)

    def show_tab(self, key):
        self.tab = key
        self.stack.set_visible_child_name(key)
        for k, (btn, mark) in self.tab_widgets.items():
            set_class(btn, "active", k == key)
            set_class(mark, "active", k == key)
        self.update_media()
        for delay in (10, 200):  # shrink back if this page is shorter
            GLib.timeout_add(delay, lambda: self.resize(1, 1))

    # --- pages ---

    def tile(self, icon, name, tab):
        btn = Gtk.Button()
        btn.get_style_context().add_class("tile")
        value = label("–", "tilevalue", 0, ellipsize=True)
        row = Gtk.Box(spacing=14)
        row.pack_start(label(icon, "icon"), False, False, 0)
        row.pack_start(vbox(label(name, "tilename", 0), value, spacing=2), True, True, 0)
        btn.add(row)
        btn.connect("clicked", lambda *_: self.show_tab(tab))
        return btn, value

    def build_dashboard(self):
        page = Gtk.Box(spacing=16)
        self.clock, self.date = label("", "clock"), label("", "date")
        clock = vbox(self.clock, self.date)
        clock.set_valign(Gtk.Align.CENTER)
        page.pack_start(clock, True, True, 0)
        self.calendar = Gtk.Calendar()
        self.calendar.set_valign(Gtk.Align.CENTER)
        self.cal_day = None
        cal = Gtk.Box()
        cal.get_style_context().add_class("tile")
        cal.pack_start(self.calendar, True, True, 0)
        page.pack_start(cal, False, False, 0)
        tiles = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        tiles.set_size_request(270, -1)
        self.tiles = {}
        for key, icon, name, tab in (("sys", "\U000f04c5", "System", "performance"),
                                     ("claude", "\u273b", "Claude", "claude"),
                                     ("price", "\U000f04f9", "Best price", "prices"),
                                     ("apps", "\U000f003b", "Updates", "apps")):
            btn, self.tiles[key] = self.tile(icon, name, tab)
            tiles.pack_start(btn, True, True, 0)
        page.pack_start(tiles, False, False, 0)
        return page

    def build_media(self):
        page = Gtk.Box(spacing=28)
        self.art_box = Gtk.Box()
        self.art_box.set_size_request(210, 210)
        self.art_box.get_style_context().add_class("art")
        self.art_icon = label("\U000f075a", "icon")
        self.art_box.pack_start(self.art_icon, True, True, 0)
        self.art_css = Gtk.CssProvider()
        self.art_box.get_style_context().add_provider(self.art_css, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
        page.pack_start(self.art_box, False, False, 0)
        self.song = label("Nothing playing", "song", 0, ellipsize=True)
        self.artist = label("", "ringname", 0, ellipsize=True)
        self.progress = Gtk.ProgressBar()
        self.times = label("", "dim", 0)
        controls = Gtk.Box(spacing=14)
        self.media_btns = {}
        for cmd, icon in (("previous", "\U000f04ae"), ("play-pause", "\U000f040a"), ("next", "\U000f04ad")):
            btn = Gtk.Button()
            btn.get_style_context().add_class("round")
            set_class(btn, "play", cmd == "play-pause")
            btn.add(label(icon, "icon"))
            btn.connect("clicked", lambda _b, c=cmd: self.media(c))
            controls.pack_start(btn, False, False, 0)
            self.media_btns[cmd] = btn
        right = vbox(self.song, self.artist, self.progress, self.times, controls, spacing=8)
        right.set_valign(Gtk.Align.CENTER)
        self.progress.set_margin_top(12)
        controls.set_margin_top(6)
        page.pack_start(right, True, True, 0)
        return page

    def build_performance(self):
        row = Gtk.Box(spacing=24)
        row.set_halign(Gtk.Align.CENTER)
        self.g_bat = Gauge(190, "Battery", "Power")
        self.g_cpu = Gauge(236, "CPU temp", "Usage", big=True)
        self.g_mem = Gauge(190, "Memory", "Storage")
        for g in (self.g_bat, self.g_cpu, self.g_mem):
            g.set_valign(Gtk.Align.CENTER)
            row.pack_start(g, False, False, 0)
        foot = Gtk.Box(spacing=8)
        self.detail = label("", "dim", 0)
        foot.pack_start(self.detail, True, True, 0)
        self.profile_btn = Gtk.Button(label="…")
        self.profile_btn.get_style_context().add_class("profile")
        self.profile_btn.set_tooltip_text("Click to switch power mode")
        self.profile_btn.connect("clicked", self.cycle_profile)
        foot.pack_end(self.profile_btn, False, False, 0)
        return vbox(row, foot, spacing=16)

    def build_claude(self):
        page = Gtk.Box(spacing=24)
        self.g_claude = Gauge(190, "5-hour limit", "Week")
        self.tok_label, self.tok_sub = label("–", "stat", 0), label("tokens today", "statsub", 0)
        self.reset_label = label("", "dim", 0)
        self.reset_label.set_margin_top(4)
        page.pack_start(vbox(self.g_claude, vbox(self.tok_label, self.tok_sub, self.reset_label), spacing=12),
                        False, False, 0)
        self.agent_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        page.pack_start(vbox(label("Agents", "heading", 0), self.agent_box, spacing=10), True, True, 0)
        return page

    def build_prices(self):
        self.price_foot = label("", "dim", 0)
        self.price_foot.set_tooltip_text(f"Edit what to watch in {dw.PRICE_CONFIG}")
        self.price_btn = Gtk.Button(label="Check now")
        self.price_btn.get_style_context().add_class("profile")
        self.price_btn.set_tooltip_text("Ask Claude for fresh prices now (takes a minute or two)")
        self.price_btn.connect("clicked", self.check_prices)
        head = Gtk.Box(spacing=8)
        head.pack_start(self.price_foot, True, True, 0)
        head.pack_end(self.price_btn, False, False, 0)
        self.price_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        return vbox(head, self.price_box, spacing=12)

    def build_apps(self):
        self.apps = AppsPage(self)
        return self.apps

    # --- updates ---

    def on_timer(self):
        if self.get_visible():
            self.update()
        else:
            self.sys.cpu()  # keep the CPU % based on the last 2 seconds
            self.tick += 1
            if self.tick % 150 == 0:  # every 5 min: stay caught up on the token logs
                self.update_tokens()
        return True

    def on_second(self):
        if self.get_visible():
            self.update_media()
        return True

    def update(self):
        now = datetime.datetime.now()
        self.clock.set_text(now.strftime("%H:%M"))
        self.date.set_text(now.strftime("%A %-d %B"))
        if self.cal_day != now.date():
            self.cal_day = now.date()
            self.calendar.select_month(now.month - 1, now.year)
            self.calendar.select_day(now.day)

        cpu, temp = self.sys.cpu(), self.sys.temp()
        ram, used, total = self.sys.ram()
        dpct, _dused, dtotal, dfree = self.sys.disk()
        cap, status = self.sys.battery()
        watts = int(dw.read(f"{self.sys.bat}/power_now", "0") or 0) / 1e6 if self.sys.bat else 0
        plugged = status in ("Charging", "Full", "Not charging")
        self.g_cpu.set(temp, "–" if temp is None else f"{temp:.0f}°C", cpu, f"{cpu:.0f}%", (70, 85), (101, 86))
        self.g_mem.set(ram, f"{used:.1f}GiB", dpct, f"{dpct:.0f}%", (101, 91), (86, 96))
        # The power arc is full at 30 W, about the most this laptop draws.
        self.g_bat.set(cap, "–" if cap is None else f"{'⚡' if plugged else ''}{cap}%",
                       watts / 30 * 100, f"{watts:.0f}W")
        self.g_bat.set_tooltip_text(status or None)
        self.detail.set_text(f"{self.sys.ghz():.1f} GHz   ·   {used:.1f} of {total:.1f} GiB memory   ·   "
                             f"{dfree:.0f} of {dtotal:.0f} GB free")
        self.tiles["sys"].set_text(f"CPU {cpu:.0f}%  ·  RAM {ram:.0f}%"
                                   + (f"  ·  {temp:.0f}°C" if temp is not None else ""))

        self.update_limits()
        self.update_agents()
        self.tiles["apps"].set_text(self.apps.status.get_text())
        if self.tick % 5 == 0:
            self.update_profile()
            self.update_prices()
            self.update_price_tile()
        if self.tick % 15 == 0:
            self.update_tokens()
        self.tick += 1

    def update_limits(self):
        data = dw.load_json(os.path.join(dw.CLAUDE_USAGE, "limits.json"))
        got, tips, resets = {}, [], []
        for key, name, short in (("five_hour", "5-hour", "5h"), ("seven_day", "Weekly", "Week")):
            pct, reset = got[key] = dw.limit_window(data, key)
            if pct is None:
                continue
            tips.append(f"{name} limit: {pct:.0f}% used, {100 - pct:.0f}% left")
            if reset:
                tips.append(f"  resets in {dw.until(reset)} "
                            f"({time.strftime('%a %-I:%M %p', time.localtime(reset))})")
                resets.append(f"{short} resets in {dw.until(reset)}")
        five, week = got["five_hour"][0], got["seven_day"][0]
        text = [("–" if p is None else f"{p:.0f}%") for p in (five, week)]
        self.g_claude.set(five, text[0], week, text[1], (75, 90), (75, 90))
        if data and data.get("updated"):
            tips.append(f"Last reported {dw.ago(data['updated'])} ago")
        self.g_claude.set_tooltip_text("\n".join(tips) or "Shows up after Claude's next reply")
        self.reset_label.set_text("\n".join(resets))
        self.tiles["claude"].set_text(f"5-hour {text[0]}  ·  week {text[1]}")

    def update_price_tile(self):
        results = (dw.load_json(os.path.join(dw.PRICE_DIR, "results.json")) or {}).get("items", {})
        items = (dw.load_json(dw.PRICE_CONFIG) or {}).get("items", [])
        out = []
        for item in items:
            r = results.get(item["name"]) or {}
            best = r.get("best")
            none = "out of stock" if r.get("offers") else "not checked yet"
            out.append(f"{item.get('short') or item['name']} "
                       + (f"${best['price']:,.0f} · {best['store']}" if best else none))
        self.tiles["price"].set_text(", ".join(out) or "Nothing on the watch list")

    # --- media ---

    def media(self, cmd):
        subprocess.run(["playerctl", cmd], timeout=3, stderr=subprocess.DEVNULL)
        GLib.timeout_add(150, self.update_media)

    def update_media(self):
        if self.tab != "media":
            return False
        fields = ("status", "title", "artist", "position", "mpris:length", "mpris:artUrl", "playerName")
        try:
            out = subprocess.run(["playerctl", "metadata", "--format", "\x1f".join("{{%s}}" % f for f in fields)],
                                 capture_output=True, text=True, timeout=2).stdout.rstrip("\n")
        except Exception:
            out = ""
        v = out.split("\x1f") if out.count("\x1f") == len(fields) - 1 else [""] * len(fields)
        status, title, artist, pos, length, art, player = v
        for btn in self.media_btns.values():
            btn.set_sensitive(bool(status))
        self.song.set_text(title or (player if status else "Nothing playing"))
        self.artist.set_text(artist or (player if status else "Play something and it shows up here"))
        self.media_btns["play-pause"].get_child().set_text(
            "\U000f03e4" if status == "Playing" else "\U000f040a")
        pos, length = (int(x) / 1e6 if x.isdigit() else 0 for x in (pos, length))
        self.progress.set_opacity(1 if length else 0)
        self.progress.set_fraction(min(1, pos / length) if length else 0)

        def clock(s):
            return f"{int(s) // 60}:{int(s) % 60:02d}"
        self.times.set_text(f"{clock(pos)} / {clock(length)}" if length else "")
        path = urllib.parse.unquote(art[7:]) if art.startswith("file://") else ""
        path = path if os.path.exists(path) else ""
        if path != self.art:
            self.art = path
            uri = Gio.File.new_for_path(path).get_uri() if path else ""
            self.art_css.load_from_data((f'* {{ background-image: url("{uri}"); }}' if path else "").encode())
            self.art_icon.set_visible(not path)
        return False


class App(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="local.patrick.shell")
        self.panel = None

    def do_startup(self):
        Gtk.Application.do_startup(self)
        for name, kind, fn in (("toggle", None, lambda *_: self.panel.toggle()),
                               ("open", GLib.VariantType.new("s"), lambda _a, v: self.panel.open(v.get_string()))):
            action = Gio.SimpleAction.new(name, kind)
            action.connect("activate", fn)
            self.add_action(action)

    def do_activate(self):
        if self.panel:  # started a second time: just open the panel
            self.panel.open()
            return
        self.panel = Panel(self)
        self.frame = Frame(self)
        self.frame.show_all()
        self.strip = HoverStrip(self, self.panel)
        self.strip.show_all()


if __name__ == "__main__":
    os.makedirs(dw.CACHE, exist_ok=True)
    App().run(None)
