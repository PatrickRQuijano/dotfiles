-- Hyprland config (Lua format, Hyprland 0.57+)
-- Docs: https://wiki.hypr.land/configuring/
-- Save this file and Hyprland reloads it automatically.
--
-- KEYBINDINGS (SUPER = the Windows key)
--   SUPER + Enter            terminal (WezTerm)
--   SUPER + Space            app launcher (Fuzzel)
--   SUPER + Q                close window
--   SUPER + E                file manager (Dolphin)
--   SUPER + B                web browser (Firefox)
--   SUPER + F                fullscreen
--   SUPER + T                toggle floating
--   SUPER + J                switch split direction
--   SUPER + arrows           move focus
--   SUPER + SHIFT + arrows   move window
--   SUPER + 1..0             go to workspace 1..10
--   SUPER + SHIFT + 1..0     send window to workspace 1..10
--   SUPER + S                show/hide scratchpad
--   SUPER + SHIFT + S        send window to scratchpad
--   SUPER + C                show/hide Claude Code
--   SUPER + D                show/hide the drop-down panel (or push the mouse to the top edge)
--   SUPER + V                clipboard history
--   SUPER + L                lock screen
--   SUPER + SHIFT + E        log out of Hyprland
--   Print                    screenshot of a region (saved + copied)
--   SHIFT + Print            screenshot of the whole screen
--   SUPER + left-drag        move a window with the mouse
--   SUPER + right-drag       resize a window with the mouse
--   3-finger swipe           switch workspace


------------------
---- MONITORS ----
------------------

-- Built-in laptop screen at 125%, same as your KDE setting
hl.monitor({
    output   = "eDP-1",
    mode     = "1920x1080@60",
    position = "0x0",
    scale    = 1.25,
})

-- Any other screen you plug in: best resolution, placed automatically
hl.monitor({
    output   = "",
    mode     = "preferred",
    position = "auto",
    scale    = "auto",
})


---------------------
---- MY PROGRAMS ----
---------------------

local terminal    = "wezterm"
local fileManager = "dolphin"
local browser     = "firefox"
local menu        = "fuzzel"


-------------------
---- AUTOSTART ----
-------------------

hl.on("hyprland.start", function ()
    hl.exec_cmd("waybar")
    hl.exec_cmd("hyprpaper")
    hl.exec_cmd("mako")
    hl.exec_cmd("hypridle")
    hl.exec_cmd("systemctl --user start hyprpolkitagent") -- password prompts for admin tasks
    hl.exec_cmd("nm-applet --indicator")                  -- Wi-Fi icon in the bar
    hl.exec_cmd("~/.config/hypr/scripts/wifi-save-systemwide.sh") -- remember Wi-Fi passwords system-wide
    hl.exec_cmd("~/.config/hypr/scripts/update-check.sh")         -- pop-up if updates are available
    hl.exec_cmd("wl-paste --watch cliphist store")        -- clipboard history
    hl.exec_cmd("~/.config/hypr/widgets/shell.py")        -- screen frame + drop-down panel (SUPER + D)
    hl.exec_cmd("~/Projects/shorts-maker/scripts/open-app.sh") -- Shorts maker app window (workspace 5)
end)


-------------------------------
---- ENVIRONMENT VARIABLES ----
-------------------------------

hl.env("XCURSOR_SIZE", "24")
hl.env("HYPRCURSOR_SIZE", "24")
hl.env("QT_QPA_PLATFORMTHEME", "kde") -- KDE apps keep their Breeze look


-----------------------
---- LOOK AND FEEL ----
-----------------------

hl.config({
    general = {
        gaps_in  = 4,
        -- 8 px screen frame (widgets/shell.py) + 6 px of wallpaper; the left bar reserves its own space
        gaps_out = { top = 14, right = 14, bottom = 14, left = 6 },

        border_size = 2,

        col = {
            active_border   = { colors = {"rgba(8fc8e8ee)", "rgba(a8d672ee)"}, angle = 45 },
            inactive_border = "rgba(2c4038aa)",
        },

        resize_on_border = true,
        allow_tearing    = false,
        layout           = "dwindle",
    },

    decoration = {
        rounding       = 10,
        rounding_power = 2,

        active_opacity   = 1.0,
        inactive_opacity = 1.0,  -- was 0.95: see-through windows force blur behind every one

        shadow = {
            enabled      = false, -- off to save GPU on the Intel UHD 620
            range        = 6,
            render_power = 3,
            color        = 0xee0b120f,
        },

        blur = {
            enabled  = true,
            size     = 4,
            passes   = 1,  -- was 2: half the blur work
            vibrancy = 0.1696,
        },
    },

    animations = {
        enabled = true,
    },
})

-- Animations (Hyprland defaults)
hl.curve("easeOutQuint",   { type = "bezier", points = { {0.23, 1},    {0.32, 1}    } })
hl.curve("easeInOutCubic", { type = "bezier", points = { {0.65, 0.05}, {0.36, 1}    } })
hl.curve("linear",         { type = "bezier", points = { {0, 0},       {1, 1}       } })
hl.curve("almostLinear",   { type = "bezier", points = { {0.5, 0.5},   {0.75, 1}    } })
hl.curve("quick",          { type = "bezier", points = { {0.15, 0},    {0.1, 1}     } })
hl.curve("easy",           { type = "spring", mass = 1, stiffness = 238.1191, damping = 24.21279333 })

hl.animation({ leaf = "global",        enabled = true,  speed = 10,   bezier = "default" })
hl.animation({ leaf = "border",        enabled = true,  speed = 5.39, bezier = "easeOutQuint" })
hl.animation({ leaf = "windows",       enabled = true,  speed = 4.79, spring = "easy" })
hl.animation({ leaf = "windowsIn",     enabled = true,  speed = 4.1,  spring = "easy",         style = "popin 87%" })
hl.animation({ leaf = "windowsOut",    enabled = true,  speed = 1.49, bezier = "linear",       style = "popin 87%" })
hl.animation({ leaf = "fadeIn",        enabled = true,  speed = 1.73, bezier = "almostLinear" })
hl.animation({ leaf = "fadeOut",       enabled = true,  speed = 1.46, bezier = "almostLinear" })
hl.animation({ leaf = "fade",          enabled = true,  speed = 3.03, bezier = "quick" })
hl.animation({ leaf = "layers",        enabled = true,  speed = 3.81, bezier = "easeOutQuint" })
hl.animation({ leaf = "layersIn",      enabled = true,  speed = 4,    bezier = "easeOutQuint", style = "fade" })
hl.animation({ leaf = "layersOut",     enabled = true,  speed = 1.5,  bezier = "linear",       style = "fade" })
hl.animation({ leaf = "fadeLayersIn",  enabled = true,  speed = 1.79, bezier = "almostLinear" })
hl.animation({ leaf = "fadeLayersOut", enabled = true,  speed = 1.39, bezier = "almostLinear" })
hl.animation({ leaf = "workspaces",    enabled = true,  speed = 1.94, bezier = "almostLinear", style = "fade" })
hl.animation({ leaf = "workspacesIn",  enabled = true,  speed = 1.21, bezier = "almostLinear", style = "fade" })
hl.animation({ leaf = "workspacesOut", enabled = true,  speed = 1.94, bezier = "almostLinear", style = "fade" })
hl.animation({ leaf = "zoomFactor",    enabled = true,  speed = 7,    bezier = "quick" })

hl.config({
    dwindle = {
        preserve_split = true,
    },
    master = {
        new_status = "master",
    },
    misc = {
        force_default_wallpaper = 0,     -- plain background if the wallpaper fails to load
        disable_hyprland_logo   = true,
        disable_splash_rendering = true, -- no joke caption at the bottom of the wallpaper
    },
    layers = {
        allow_new_top_layers_over_existing_fullscreen = true,
    },
})


---------------
---- INPUT ----
---------------

hl.config({
    input = {
        kb_layout  = "us",
        kb_variant = "",
        kb_model   = "",
        kb_options = "",
        kb_rules   = "",

        follow_mouse = 1,
        sensitivity  = 0, -- -1.0 to 1.0

        touchpad = {
            natural_scroll       = false,
            tap_to_click         = true,
            disable_while_typing = true,
        },
    },
})

-- 3-finger horizontal swipe on the touchpad switches workspace
hl.gesture({
    fingers   = 3,
    direction = "horizontal",
    action    = "workspace",
})

-- TrackPoint: natural scrolling, same as your KDE setting
hl.device({
    name           = "tpps/2-elan-trackpoint",
    natural_scroll = true,
})


---------------------
---- KEYBINDINGS ----
---------------------

local mainMod = "SUPER"

-- Apps
hl.bind(mainMod .. " + Return", hl.dsp.exec_cmd(terminal))
hl.bind(mainMod .. " + Space",  hl.dsp.exec_cmd(menu))
hl.bind(mainMod .. " + E",      hl.dsp.exec_cmd(fileManager))
hl.bind(mainMod .. " + B",      hl.dsp.exec_cmd(browser))
hl.bind(mainMod .. " + D",      hl.dsp.exec_cmd("gapplication action local.patrick.shell toggle"))
hl.bind(mainMod .. " + V",      hl.dsp.exec_cmd("cliphist list | fuzzel --dmenu --prompt 'Clipboard: ' | cliphist decode | wl-copy"))

-- Windows
hl.bind(mainMod .. " + Q", hl.dsp.window.close())
hl.bind(mainMod .. " + F", hl.dsp.window.fullscreen())
hl.bind(mainMod .. " + T", hl.dsp.window.float({ action = "toggle" }))
hl.bind(mainMod .. " + P", hl.dsp.window.pseudo())
hl.bind(mainMod .. " + J", hl.dsp.layout("togglesplit"))

-- Session
hl.bind(mainMod .. " + L",         hl.dsp.exec_cmd("loginctl lock-session"))
hl.bind(mainMod .. " + SHIFT + E", hl.dsp.exec_cmd("command -v hyprshutdown >/dev/null 2>&1 && hyprshutdown || hyprctl dispatch 'hl.dsp.exit()'"))

-- Screenshots: saved to ~/Pictures/Screenshots and copied to the clipboard
local shotFile = "~/Pictures/Screenshots/$(date +%Y-%m-%d_%H-%M-%S).png"
hl.bind("Print",         hl.dsp.exec_cmd("f=" .. shotFile .. "; grim -g \"$(slurp)\" $f && wl-copy < $f && notify-send 'Screenshot saved' \"$f\""))
hl.bind("SHIFT + Print", hl.dsp.exec_cmd("f=" .. shotFile .. "; grim $f && wl-copy < $f && notify-send 'Screenshot saved' \"$f\""))

-- Move focus
hl.bind(mainMod .. " + left",  hl.dsp.focus({ direction = "left" }))
hl.bind(mainMod .. " + right", hl.dsp.focus({ direction = "right" }))
hl.bind(mainMod .. " + up",    hl.dsp.focus({ direction = "up" }))
hl.bind(mainMod .. " + down",  hl.dsp.focus({ direction = "down" }))

-- Move the window itself
hl.bind(mainMod .. " + SHIFT + left",  hl.dsp.window.move({ direction = "left" }))
hl.bind(mainMod .. " + SHIFT + right", hl.dsp.window.move({ direction = "right" }))
hl.bind(mainMod .. " + SHIFT + up",    hl.dsp.window.move({ direction = "up" }))
hl.bind(mainMod .. " + SHIFT + down",  hl.dsp.window.move({ direction = "down" }))

-- Workspaces 1-10
for i = 1, 10 do
    local key = i % 10 -- 10 maps to key 0
    hl.bind(mainMod .. " + " .. key,         hl.dsp.focus({ workspace = i }))
    hl.bind(mainMod .. " + SHIFT + " .. key, hl.dsp.window.move({ workspace = i }))
end

-- Scratchpad: a hidden workspace you can pop up over everything
hl.bind(mainMod .. " + S",         hl.dsp.workspace.toggle_special("magic"))
hl.bind(mainMod .. " + SHIFT + S", hl.dsp.window.move({ workspace = "special:magic" }))

-- Claude Code drop-down terminal (also the Claude button in the top bar)
hl.bind(mainMod .. " + C", hl.dsp.exec_cmd("~/.config/hypr/claude-toggle.sh"))

-- Scroll through workspaces with SUPER + mouse wheel
hl.bind(mainMod .. " + mouse_down", hl.dsp.focus({ workspace = "e+1" }))
hl.bind(mainMod .. " + mouse_up",   hl.dsp.focus({ workspace = "e-1" }))

-- Move/resize windows with SUPER + left/right mouse drag
hl.bind(mainMod .. " + mouse:272", hl.dsp.window.drag(),   { mouse = true })
hl.bind(mainMod .. " + mouse:273", hl.dsp.window.resize(), { mouse = true })

-- Laptop keys: volume, mic, brightness (work even on the lock screen)
hl.bind("XF86AudioRaiseVolume", hl.dsp.exec_cmd("wpctl set-volume -l 1 @DEFAULT_AUDIO_SINK@ 5%+"), { locked = true, repeating = true })
hl.bind("XF86AudioLowerVolume", hl.dsp.exec_cmd("wpctl set-volume @DEFAULT_AUDIO_SINK@ 5%-"),      { locked = true, repeating = true })
hl.bind("XF86AudioMute",        hl.dsp.exec_cmd("wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle"),     { locked = true, repeating = true })
hl.bind("XF86AudioMicMute",     hl.dsp.exec_cmd("wpctl set-mute @DEFAULT_AUDIO_SOURCE@ toggle"),   { locked = true, repeating = true })
hl.bind("XF86MonBrightnessUp",  hl.dsp.exec_cmd("brightnessctl -e4 -n2 set 5%+"),                  { locked = true, repeating = true })
hl.bind("XF86MonBrightnessDown",hl.dsp.exec_cmd("brightnessctl -e4 -n2 set 5%-"),                  { locked = true, repeating = true })

-- Media keys
hl.bind("XF86AudioNext",  hl.dsp.exec_cmd("playerctl next"),       { locked = true })
hl.bind("XF86AudioPause", hl.dsp.exec_cmd("playerctl play-pause"), { locked = true })
hl.bind("XF86AudioPlay",  hl.dsp.exec_cmd("playerctl play-pause"), { locked = true })
hl.bind("XF86AudioPrev",  hl.dsp.exec_cmd("playerctl previous"),   { locked = true })


--------------------------------
---- WINDOWS AND WORKSPACES ----
--------------------------------

-- Ignore apps that try to maximize themselves
hl.window_rule({
    name  = "suppress-maximize-events",
    match = { class = ".*" },
    suppress_event = "maximize",
})

-- Fix some dragging issues with XWayland
hl.window_rule({
    name  = "fix-xwayland-drags",
    match = {
        class      = "^$",
        title      = "^$",
        xwayland   = true,
        float      = true,
        fullscreen = false,
        pin        = false,
    },
    no_focus = true,
})

-- Small dialog-type apps open floating
hl.window_rule({
    name  = "float-utilities",
    match = { class = "^(org.pulseaudio.pavucontrol|nm-connection-editor|org.kde.polkit-kde-authentication-agent-1|hyprpolkitagent)$" },
    float = true,
})

-- Fixed homes for apps, so SUPER + number always takes you to the same thing:
--   1 code · 2 terminals/agents (terminals open wherever you are) · 3 browser · 4 chat · 5 Shorts maker
hl.window_rule({ name = "ws-code",    match = { class = "^(Code)$" },    workspace = "1" })
hl.window_rule({ name = "ws-browser", match = { class = "^(firefox)$" }, workspace = "3" })
hl.window_rule({ name = "ws-chat",    match = { class = "^(discord|vesktop)$" }, workspace = "4" })
-- 5 Shorts maker (its own Chrome app window); "silent" so it doesn't pull you there at login
hl.window_rule({ name = "ws-shorts",  match = { class = "^(chrome-127\\.0\\.0\\.1__-Default)$" }, workspace = "5 silent" })

-- Vesktop is slightly see-through, with the wallpaper blurred behind it.
-- First number: when focused, second: when not. Only this window pays the blur cost.
hl.window_rule({ name = "vesktop-glass", match = { class = "^(vesktop)$" }, opacity = "0.90 0.85" })

-- The panel slides out of the top edge
hl.layer_rule({ name = "shell-panel-slide", match = { namespace = "^shell-panel$" }, animation = "slide top" })

-- The SUPER + C Claude drop-down always lives on its hidden workspace
hl.window_rule({ name = "claude-dropdown", match = { class = "^(claude-code)$" }, workspace = "special:claude" })
