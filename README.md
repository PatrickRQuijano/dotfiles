# dotfiles

My Hyprland setup on Arch Linux, with the Catppuccin Mocha colour scheme.

| | |
|---|---|
| Window manager | Hyprland (Lua config) |
| Bar | Waybar |
| Launcher | Fuzzel |
| Terminal | WezTerm |
| Notifications | Mako |
| Lock / idle | Hyprlock + Hypridle (custom frosted-glass lock screen) |
| Login | SDDM with my custom `glass` theme (Qt 6) |
| Wallpaper | Hyprpaper |

## Install
```bash
git clone https://github.com/PatrickRQuijano/dotfiles ~/Projects/dotfiles
cd ~/Projects/dotfiles && ./install.sh
```
### Login screen
```bash
./sddm/install.sh   # needs sudo; copies the theme + wallpaper and makes it the active theme
```

### Lock screen
Shows a frosted screenshot of your desktop, a greeting based on the time of day, a two-tone clock, now-playing and battery. Helper script: `config/hypr/scripts/lockinfo.sh`.

### How it works
`install.sh` symlinks each folder in `config/` into `~/.config/`, backing up anything already there.
Since `~/.config` points to this repo, any change you make to a config is already a change in the repo: just commit and push.
