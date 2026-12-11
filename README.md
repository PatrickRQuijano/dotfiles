# dotfiles

My Hyprland setup on Arch Linux, with the Catppuccin Mocha colour scheme.

| | |
|---|---|
| Window manager | Hyprland (Lua config) |
| Bar | Waybar |
| Launcher | Fuzzel |
| Terminal | WezTerm |
| Notifications | Mako |
| Lock / idle | Hyprlock + Hypridle |
| Wallpaper | Hyprpaper |

## Install
```bash
git clone https://github.com/PatrickRQuijano/dotfiles ~/Projects/dotfiles
cd ~/Projects/dotfiles && ./install.sh
```
`install.sh` symlinks each folder in `config/` into `~/.config/`, backing up anything already there.
Since `~/.config` points to this repo, any change you make to a config is already a change in the repo: just commit and push.
