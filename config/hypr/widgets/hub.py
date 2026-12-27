#!/usr/bin/env python3
"""The logo button at the left end of the top bar, and the panel it opens:
Overview, System, Claude, Prices and Apps.

Hover over the logo to open the panel; move the mouse away to close it.
Custom logo: save a picture in this folder as logo.svg, logo.png, logo.jpg or logo.webp.
It shows up straight away; delete it to get the Arch logo back.
Photo on the Overview page: the same, but named photo.jpg (or .png, .webp). Without one the
page is just the calendar and summaries. Git ignores both files, so they stay private.

The readings (CPU, Claude limits, prices, packages) come from desktop-widgets.py next to
this file, which must stay here. While the panel is closed almost nothing runs.

The top bar is Waybar; its "margin-left" leaves the gap this button sits in.
Restart after editing:
    pkill -f '^python3 .*widgets/hub.py'; hyprctl dispatch "hl.dsp.exec_cmd('~/.config/hypr/widgets/hub.py')"
"""
import datetime
import importlib.util
import math
import os
import time

HERE = os.path.dirname(os.path.realpath(__file__))
_spec = importlib.util.spec_from_file_location("desktop_widgets", os.path.join(HERE, "desktop-widgets.py"))
dw = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(dw)  # also selects the GTK versions
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, GtkLayerShell, Pango  # noqa: E402

# ---------- sizes and colours ----------

BG = "#14201b"
LEFT, TOP = 10, 6          # where the logo sits, in line with the bar's buttons
LOGO_W, LOGO_H = 42, 32
LOGO_PIC = 28              # size of a custom logo picture inside the button
PANEL_WIDTH = 860
PHOTO_W, PHOTO_H = 232, 276  # the photo card on the Overview page
OPEN_DELAY, CLOSE_DELAY = 120, 400  # milliseconds

TEXT, SUBTEXT, ACCENT, WARN, CRIT = dw.TEXT, dw.SUBTEXT, dw.CPU_C, dw.WARN, dw.CRIT
SKY, LAVENDER, MEADOW, GOLD, TEAL = dw.CPU_C, dw.RAM_C, dw.BAT_C, dw.TEMP_C, dw.DISK_C

TABS = [("overview", "\U000f056e", "Overview", SKY), ("system", "\U000f04c5", "System", MEADOW),
        ("claude", "\u273b", "Claude", LAVENDER), ("prices", "\U000f04f9", "Prices", GOLD),
        ("apps", "\U000f003b", "Apps", TEAL)]

CSS = dw.CSS + f"""
* {{ font-family: "Roboto", "JetBrainsMono Nerd Font", sans-serif; }}
.icon {{ font-family: "JetBrainsMono Nerd Font"; }}
.logo {{ background: rgba(20, 32, 27, 0.82); border-radius: 10px; color: {SKY}; }}
.logo.open {{ background: {SKY}; color: {BG}; }}
.logo .icon {{ font-size: 19px; }}
.panel {{ background: {BG}; border: 1px solid rgba(143, 200, 232, 0.3); border-radius: 20px;
          padding: 10px 22px 22px 22px; }}

button.tab {{ background: transparent; border: none; border-radius: 12px; padding: 7px 4px 5px 4px; color: {SUBTEXT}; }}
button.tab:hover {{ background: rgba(232, 241, 236, 0.06); }}
button.tab .icon {{ font-size: 20px; }}
button.tab .tabname {{ font-size: 13px; }}
.mark {{ background: transparent; min-height: 3px; border-radius: 3px 3px 0 0; }}
.line {{ background: rgba(232, 241, 236, 0.14); min-height: 1px; }}

.photo {{ border-radius: 16px; background-size: cover; background-position: center; }}
.tile {{ background: rgba(168, 214, 114, 0.07); border-radius: 16px; padding: 14px 16px; }}
button.tile {{ border: none; }}
button.tile:hover {{ background: rgba(143, 200, 232, 0.14); }}
.tile .icon {{ font-size: 22px; }}
.tilename {{ color: {SUBTEXT}; font-size: 12px; }}
.tilevalue {{ color: {TEXT}; font-size: 14px; }}
.big {{ color: {TEXT}; font-size: 30px; }}
.huge {{ color: {TEXT}; font-size: 38px; }}
.ringname {{ color: {SUBTEXT}; font-size: 14px; }}
.side {{ color: {TEXT}; font-size: 15px; }}
.sidename {{ color: {SUBTEXT}; font-size: 12px; }}
.heading {{ color: {TEXT}; font-size: 16px; }}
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
                  background: rgba(143, 200, 232, 0.14); }}
button.profile:hover {{ background: rgba(143, 200, 232, 0.26); }}
button.agent {{ background: rgba(168, 214, 114, 0.07); border: none; border-radius: 12px; padding: 8px 12px; }}
"""


for _key, _icon, _name, _color in TABS:  # each section has its own colour
    CSS += (f".c-{_key}, button.tab.c-{_key}.active {{ color: {_color}; }}\n"
            f".mark.c-{_key}.active {{ background: {_color}; }}\n")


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


def arc_image(size, stroke, arc, base, color, pct):
    """One arc of a gauge: dim track + coloured part."""
    c, r = size / 2, (size - stroke) / 2

    def d(length):
        a, b = math.radians(arc[0]), math.radians(arc[0] + length)
        return (f"M {c + r * math.cos(a):.2f} {c + r * math.sin(a):.2f} "
                f"A {r} {r} 0 0 1 {c + r * math.cos(b):.2f} {c + r * math.sin(b):.2f}")
    style = f'fill="none" stroke-width="{stroke}" stroke-linecap="round"'
    svg = f'<path d="{d(arc[1])}" {style} stroke="{base}" stroke-opacity="0.18"/>'
    if pct > 0:
        svg += f'<path d="{d(arc[1] * pct / 100)}" {style} stroke="{color}"/>'
    return css_image(f"hub-{size}-{arc[0]}-{base.strip('#')}-{color.strip('#')}-{pct}", svg, size)


class Gauge(Gtk.Fixed):
    """Two arcs: the main reading (number in the middle) and a second one (text on the right)."""

    def __init__(self, size, name, side_name, colors, big=False):
        super().__init__()
        self.colors = colors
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

    def set(self, pct, text, side_pct, side_text, warn=(101, 101), side_warn=(101, 101), low=(-1, -1)):
        def pick(p, levels, base):
            return CRIT if p >= levels[1] else WARN if p >= levels[0] else base
        pct, side_pct = (int(round(max(0, min(100, p or 0)))) for p in (pct, side_pct))
        self.value.set_text(text)
        self.side.set_text(side_text)
        main = CRIT if pct <= low[1] else WARN if pct <= low[0] else pick(pct, warn, self.colors[0])
        state = (main, pct, pick(side_pct, side_warn, self.colors[1]), side_pct)
        if state == self.state:
            return
        self.state = state
        images = [arc_image(self.size, self.stroke, MAIN_ARC, self.colors[0], *state[:2]),
                  arc_image(self.size, self.stroke, SIDE_ARC, self.colors[1], *state[2:])]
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


class Logo(Gtk.Window):
    """The button at the left end of the bar. Hover opens the panel."""

    def __init__(self, app, panel):
        super().__init__(application=app)
        layer_window(self, "hub-logo", GtkLayerShell.Layer.TOP, (EDGE.TOP, EDGE.LEFT), exclusive=-1)
        GtkLayerShell.set_margin(self, EDGE.TOP, TOP)
        GtkLayerShell.set_margin(self, EDGE.LEFT, LEFT)
        self.panel, self.timer = panel, None
        self.face = Gtk.Box()
        self.face.set_size_request(LOGO_W, LOGO_H)
        self.face.get_style_context().add_class("logo")
        self.glyph = label("\U000f08c7", "icon")
        self.face.pack_start(self.glyph, True, True, 0)
        self.css = Gtk.CssProvider()
        self.face.get_style_context().add_provider(self.css, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
        self.load_picture()
        self.watch = Gio.File.new_for_path(HERE).monitor_directory(Gio.FileMonitorFlags.NONE, None)
        self.watch.connect("changed", self.folder_changed)
        self.add(self.face)
        self.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK
                        | Gdk.EventMask.BUTTON_PRESS_MASK)
        self.connect("enter-notify-event", self.enter)
        self.connect("leave-notify-event", self.leave)
        self.connect("button-press-event", lambda *_: self.panel.open())
        panel.connect("show", lambda *_: set_class(self.face, "open", True))
        panel.connect("hide", lambda *_: set_class(self.face, "open", False))

    def folder_changed(self, _m, file, *_):
        if file.get_basename().startswith("logo."):
            GLib.timeout_add(300, self.load_picture)  # give the copy a moment to finish
        elif file.get_basename().startswith("photo."):
            GLib.timeout_add(300, self.panel.load_photo)

    def load_picture(self):
        """Use logo.svg/png/jpg/webp from this folder if there is one, else the Arch logo."""
        css = ""
        for ext in ("svg", "png", "jpg", "jpeg", "webp"):
            path = os.path.join(HERE, f"logo.{ext}")
            if not os.path.exists(path):
                continue
            try:
                out = []
                for scale in (1, 2):
                    pic = GdkPixbuf.Pixbuf.new_from_file_at_size(path, LOGO_PIC * scale, LOGO_PIC * scale)
                    out.append(os.path.join(dw.CACHE, f"logo-{os.stat(path).st_mtime_ns}@{scale}.png"))
                    pic.savev(out[-1], "png", [], [])
                w, h = pic.get_width() / 2, pic.get_height() / 2
                css = (f'* {{ background-image: -gtk-scaled(url("file://{out[0]}"), url("file://{out[1]}")); '
                       f'background-size: {w}px {h}px; background-repeat: no-repeat; background-position: center; }}')
                break
            except (GLib.Error, OSError) as e:
                print(f"Can't use {path}: {e}", flush=True)
        self.css.load_from_data(css.encode())
        self.glyph.set_opacity(0 if css else 1)
        return False

    def enter(self, *_):
        self.panel.cancel_close()
        if not self.timer:
            self.timer = GLib.timeout_add(OPEN_DELAY, self.fire)

    def leave(self, _w, e):
        if e.detail == Gdk.NotifyType.INFERIOR:
            return
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = None
        self.panel.close_soon()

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
        layer_window(self, "hub-panel", GtkLayerShell.Layer.TOP, (EDGE.TOP, EDGE.LEFT), exclusive=-1)
        GtkLayerShell.set_margin(self, EDGE.TOP, TOP + LOGO_H + 6)
        GtkLayerShell.set_margin(self, EDGE.LEFT, LEFT)
        provider = Gtk.CssProvider()
        provider.load_from_data(CSS.encode())
        Gtk.StyleContext.add_provider_for_screen(self.get_screen(), provider, Gtk.STYLE_PROVIDER_PRIORITY_USER)

        self.sys = dw.System()
        self.tokens = dw.TodayTokens()
        self.agents_mod = dw.load_agents_module()
        self.agent_key = self.price_key = self.close_timer = None
        self.profile, self.tick = "", 0

        self.stack = Gtk.Stack()
        self.stack.set_vhomogeneous(False)
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_transition_duration(140)
        self.tab_widgets = {}
        tabs = Gtk.Box(homogeneous=True, spacing=4)
        for key, icon, name, _color in TABS:
            btn = Gtk.Button()
            btn.get_style_context().add_class("tab")
            btn.add(vbox(label(icon, "icon"), label(name, "tabname"), spacing=1))
            btn.connect("clicked", lambda _b, k=key: self.show_tab(k))
            mark = Gtk.Box()
            mark.get_style_context().add_class("mark")
            mark.set_margin_start(24)
            mark.set_margin_end(24)
            for w in (btn, mark):
                w.get_style_context().add_class(f"c-{key}")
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
        self.add(body)
        body.show_all()

        self.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.connect("enter-notify-event", lambda *_: self.cancel_close())
        self.connect("leave-notify-event", self.on_leave)
        self.show_tab("overview")
        self.update_tokens()
        GLib.timeout_add_seconds(2, self.on_timer)

    # --- opening and closing ---

    def open(self, tab=None):
        self.cancel_close()
        if tab in self.tab_widgets:
            self.show_tab(tab)
        if not self.get_visible():
            self.tick = 0
            self.show()
            self.update()

    def close_panel(self):
        self.cancel_close()
        self.hide()

    def cancel_close(self):
        if self.close_timer:
            GLib.source_remove(self.close_timer)
            self.close_timer = None

    def on_leave(self, _w, e):
        if e.detail != Gdk.NotifyType.INFERIOR:
            self.close_soon()

    def close_soon(self):
        if self.close_timer or not self.get_visible():
            return

        def done():
            self.close_timer = None
            self.hide()
            return False
        self.close_timer = GLib.timeout_add(CLOSE_DELAY, done)

    def show_tab(self, key):
        self.stack.set_visible_child_name(key)
        for k, (btn, mark) in self.tab_widgets.items():
            set_class(btn, "active", k == key)
            set_class(mark, "active", k == key)
        for delay in (10, 200):  # shrink back if this page is shorter
            GLib.timeout_add(delay, lambda: self.resize(1, 1))

    # --- pages ---

    def tile(self, icon, name, tab):
        btn = Gtk.Button()
        btn.get_style_context().add_class("tile")
        value = label("–", "tilevalue", 0, ellipsize=True)
        row = Gtk.Box(spacing=14)
        row.pack_start(label(icon, f"icon c-{tab}"), False, False, 0)
        row.pack_start(vbox(label(name, "tilename", 0), value, spacing=2), True, True, 0)
        btn.add(row)
        btn.connect("clicked", lambda *_: self.show_tab(tab))
        return btn, value

    def build_overview(self):
        page = Gtk.Box(spacing=16)
        self.photo = Gtk.Box()
        self.photo.set_size_request(PHOTO_W, PHOTO_H)
        self.photo.get_style_context().add_class("photo")
        self.photo.set_no_show_all(True)
        self.photo_css = Gtk.CssProvider()
        self.photo.get_style_context().add_provider(self.photo_css, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
        self.load_photo()
        page.pack_start(self.photo, False, False, 0)
        self.calendar = Gtk.Calendar()
        self.calendar.set_valign(Gtk.Align.CENTER)
        self.cal_day = None
        cal = Gtk.Box()
        cal.get_style_context().add_class("tile")
        cal.pack_start(self.calendar, True, True, 0)
        page.pack_start(cal, False, False, 0)
        tiles = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.tiles = {}
        for key, icon, name, _color in TABS[1:]:
            btn, self.tiles[key] = self.tile(icon, name, key)
            tiles.pack_start(btn, True, True, 0)
        page.pack_start(tiles, True, True, 0)
        return page

    def load_photo(self):
        """Fill the photo card with photo.jpg/png/webp from this folder; hide it if there's none."""
        css = ""
        for ext in ("jpg", "jpeg", "png", "webp"):
            path = os.path.join(HERE, f"photo.{ext}")
            if not os.path.exists(path):
                continue
            try:
                full = GdkPixbuf.Pixbuf.new_from_file(path)
                out = []
                for scale in (1, 2):  # shrink to fill the card, so it's sharp and light on memory
                    k = max(PHOTO_W * scale / full.get_width(), PHOTO_H * scale / full.get_height())
                    pic = full.scale_simple(math.ceil(full.get_width() * k), math.ceil(full.get_height() * k),
                                            GdkPixbuf.InterpType.HYPER)
                    out.append(os.path.join(dw.CACHE, f"photo-{os.stat(path).st_mtime_ns}@{scale}.png"))
                    pic.savev(out[-1], "png", [], [])
                css = f'* {{ background-image: -gtk-scaled(url("file://{out[0]}"), url("file://{out[1]}")); }}'
                break
            except (GLib.Error, OSError) as e:
                print(f"Can't use {path}: {e}", flush=True)
        self.photo_css.load_from_data(css.encode())
        self.photo.set_visible(bool(css))
        return False

    def build_system(self):
        row = Gtk.Box(spacing=16)
        row.set_halign(Gtk.Align.CENTER)
        self.g_bat = Gauge(184, "Battery", "Power", (MEADOW, GOLD))
        self.g_cpu = Gauge(220, "CPU", "Temp", (SKY, TEAL), big=True)
        self.g_mem = Gauge(184, "Memory", "Disk used", (LAVENDER, TEAL))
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
        self.g_claude = Gauge(184, "5-hour limit", "Week", (SKY, LAVENDER))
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

    def update(self):
        now = datetime.datetime.now()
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
        self.g_cpu.set(cpu, f"{cpu:.0f}%", temp, "–" if temp is None else f"{temp:.0f}°C", (101, 86), (70, 85))
        self.g_mem.set(ram, f"{used:.1f}GiB", dpct, f"{dpct:.0f}%", (101, 91), (86, 96))
        # The power arc is full at 30 W, about the most this laptop draws.
        self.g_bat.set(cap, "–" if cap is None else f"{'\U000f140b' if plugged else ''}{cap}%",
                       watts / 30 * 100, f"{watts:.0f}W", low=(-1, -1) if plugged or cap is None else (25, 10))
        self.g_bat.set_tooltip_text(status or None)
        self.detail.set_text(f"{self.sys.ghz():.1f} GHz   ·   {used:.1f} of {total:.1f} GiB memory   ·   "
                             f"{dfree:.0f} of {dtotal:.0f} GB free")
        self.tiles["system"].set_text(f"CPU {cpu:.0f}%  ·  RAM {ram:.0f}%"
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
        self.tiles["prices"].set_text(", ".join(out) or "Nothing on the watch list")


class App(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="local.patrick.hub")
        self.panel = None

    def do_activate(self):
        if self.panel:  # started a second time: just open the panel
            self.panel.open()
            return
        self.panel = Panel(self)
        self.logo = Logo(self, self.panel)
        self.logo.show_all()


if __name__ == "__main__":
    os.makedirs(dw.CACHE, exist_ok=True)
    App().run(None)
