# Sway configuration

A modular Sway setup ported from the i3 configuration: same `$mod` key,
keybindings, workspace model, monitors, theme palette, rofi menus, tmux
session toggles, wallpaper system and scripts, with Wayland-native
replacements for the X11-only pieces.

## Layout

`config` includes the same module split as i3:

| File | Contents |
|------|----------|
| `base.conf` | reload/restart, terminal, wallpaper picker, lock, system mode |
| `menu.conf` | rofi launchers, app shortcuts, tmux sessions, kitty dropdown |
| `mediakeys.conf` | screenshots, brightness, audio, media keys |
| `appearance.conf` | borders, gaps, gap modes, theme include |
| `input.conf` | keyboard (XKB remap + repeat), touchpad, mouse, cursor |
| `windowmanagement.conf` | focus/move, split, floating, scratchpad, resize |
| `workspaces.conf` | per-monitor workspace keys (`nop` markers for the daemon), pins |
| `windowrules.conf` | `app_id`/`class` floating rules |
| `autostart.conf` | launches `scripts/sway-autostart` |

Runtime state lives under `~/.local/state/sway/` (autostart log) and
`~/.local/state/sway-theme-sync/` (mode/log).

## Waybar

Waybar is configured under `~/.config/sway/waybar/` (not `~/.config/waybar/`,
which belongs to the `hypr` package) and is launched with
`-c ~/.config/sway/waybar/config -s ~/.config/sway/waybar/style.css`.

- `sway/workspaces`, `sway/window`, `sway/mode` replace i3bar's workspace
  buttons and the i3blocks `active-window` block.
- Native modules replace i3blocks: `clock#date`, `cpu`, `memory`, `temperature`,
  `backlight`, `wireplumber` (volume + pavucontrol click), `network`,
  `bluetooth`, `power-profiles-daemon`, `battery`, `tray`.
- `custom/weather` (`scripts/waybar-weather`), `custom/layout`
  (`scripts/waybar-layout`), `custom/keybindings` and `custom/power` reuse
  ported scripts; quick-launch icons mirror the i3blocks launcher blocks.
- `style.css` imports generated `theme.css` (`@define-color` tokens) written by
  `scripts/sway-theme-apply` from the active theme, so Waybar follows themes
  and the automatic light/dark schedule.
- `config` is a two-entry array: landscape (`DP-4`, `DP-6`) keeps the full
  module set; the portrait bar (`HDMI-A-2`) omits the system-monitoring modules
  (CPU, memory, temperature, battery), the network module and weather. On the
  portrait bar, backlight, volume, Bluetooth and power profile are icon-only and
  the clock shows `HH:MM`. The app-shortcut launcher group was removed from all
  bars.

## Themes (shared with i3)

The theme library stays in the `i3` package at `~/.config/i3/themes/` and is
shared by both window managers so there is one source of truth for palettes,
rofi themes, terminal palettes and wallpapers.

- Sway borders include `~/.config/i3/themes/active/i3.conf` directly.
- `scripts/sway-theme-apply` reads that file and generates:
  - `~/.config/sway/waybar/theme.css`
  - `~/.config/sway/rofi/theme-active.rasi`
  - `~/.config/sway/mako/config`
  - `~/.config/sway/swaylock/config`
- `scripts/sway-switch-theme <name>` updates the shared `themes/active` symlink,
  regenerates those files, runs `swaymsg reload` and signals Waybar (`SIGUSR2`)
  / `makoctl reload`.
- `scripts/sway-theme-sync` is the port of `i3-theme-sync`: reads KDE
  NightTime's schedule (falling back to `knighttimerc`), applies the
  `theme-sync.conf` dark/light pair, updates GTK/KDE palettes, kitty/Ghostty
  session palettes and wallpaper. `DARK`/`LIGHT` default to `gruvbox` /
  `gruvbox-light`.
- `scripts/sway-theme-picker` is the fzf theme picker.

Generated files are gitignored (see repo `.gitignore`); the tracked files are
templates/wrappers only.

## Wallpapers

Wallpapers remain in `~/.config/i3/wallpapers/` (shared with i3).
`scripts/sway-fehbg` uses `swaybg` with per-output `-o/-i` arguments chosen
from each output's logical rect (portrait vs landscape), falling back to a
single fill image. `scripts/sway-switch-wallpaper` is the port of
`i3-switch-wallpaper`: generates host/mode `landscape.jpg`/`portrait.jpg` with
ImageMagick, using `swaymsg -t get_outputs` sizes, and applies immediately when
the selected mode is current.

Files are written to `~/.config/i3/wallpapers/<host>/<mode>/`; defaults are
`26342.jpg` (dark) and `mountain-lake.jpg` (light).

## Per-monitor workspaces (sway-multimonitor.pl)

`scripts/sway-multimonitor.pl` is the Perl daemon ported from
`i3-multimonitor.pl`. It uses the same `SwayConnect` IPC wrapper
(`SWAYSOCK`), subscribes to Sway `binding` events for the `nop` markers in
`workspaces.conf`, and maps `$mod+1..8`, `$mod+Shift+1..8`,
`$mod+Ctrl+Shift+1..8` and `$mod+Shift+b` to `<prefix>:<number>` workspaces on
the focused output.

Host mapping lives in `monitors/monitors.conf` using Sway DRM output names
(destro: `DP-4`=A, `DP-6`=B, `HDMI-A-2`=C; blackslate: `eDP-1`=A,
`HDMI-A-1`=B). Unknown hosts auto-assign A, B, C... with the focused output
first. Workspaces are pinned to outputs in `workspaces.conf` (multiple outputs
listed for laptops/desktops).

`scripts/sway-move-workspace` moves a container to the next/previous
workspace on the focused monitor (`$mod+Shift+Page_Down/Page_Up`).

## Input / keyboard

`input.conf` applies the same remap as niri and Plasma through libxkbcommon's
user XKB path (`~/.config/xkb`): Caps Lock -> additional Ctrl, Right Alt ->
additional Super, via `xkb_options caps:ctrl_modifier,custom:ralt_super`.
Keyboard repeat is 300 ms / 50 Hz, numlock enabled. Touchpad settings mirror
niri (`tap`, `natural_scroll`, `dwt`, `drag`).

## Monitor layouts

Layouts are defined natively in `monitors/outputs/<hostname>.conf` and
included from `config` via wordexp (`include .../outputs/$(hostname -s).conf`).
Sway re-applies config output directives on every `swaymsg reload`, which is
required because `sway-theme-sync` reloads Sway when switching themes; runtime
`swaymsg output` changes alone are reset by a reload.

- `outputs/destro.conf` — 3 outputs: `HDMI-A-2` portrait at 0,240
  (transform 90, upright), `DP-6` at 1080,0, `DP-4` at 1080,1080
  (focused/primary).
- `outputs/blackslate.conf` — `eDP-1` 2736x1824 scale 2; `HDMI-A-1` disabled.

`monitors/select-monitor.sh` still runs the host scripts
(`monitor-destro.sh`, `monitor-blackslate.sh`, fallback `monitor.sh`) for
idempotent re-application and unknown hosts, then applies the wallpaper.
`monitor-destro.sh` and `outputs/destro.conf` must be kept in sync.

`swaybg_command -` in `appearance.conf` disables Sway's built-in bare `swaybg`
spawner (which logged "Could not find config for output" on reload); wallpaper
is exclusively managed by `sway-fehbg`.

## Session startup (`scripts/sway-autostart`)

Adapted from the Hyprland standalone startup script:

- dismisses Sway's "Proprietary GPU drivers are not supported" swaynag if the
  proprietary nvidia module is loaded (this machine drives displays with
  amdgpu/radeonsi while the RTX 3060 is CUDA-only; the warning is a false
  positive). For a cleaner start, a local
  `/usr/local/share/wayland-sessions/sway.desktop` with
  `Exec=sway --unsupported-gpu` can be used instead.
- exports the session environment to systemd/D-Bus
  (`dbus-update-activation-environment --systemd --all`)
- PAM KWallet unlock (`/usr/lib/pam_kwallet_init`) and waits for the KWallet
  portal bus name
- starts `xdg-desktop-portal.service`
- applies monitor layout and wallpaper (`select-monitor.sh`)
- generates theme files (`sway-theme-apply`) before starting Waybar/mako
- starts `waybar`, `mako`, `nm-applet`, `blueman-applet`,
  polkit-kde agent, `udiskie`, `cachy-update --tray`, `onedrivegui-launch`,
  `xembedsniproxy` (XEmbed->SNI tray bridge once XWayland answers),
  `swayidle` (lock at 480 s, DPMS off at 600 s, lock before sleep),
  `swayosd-server` (volume/brightness OSD), `gammastep` (Wayland night-light:
  6500K day / 3500K night, Montreal coordinates from
  `~/.config/gammastep/config.ini`), `kitty-dropdown --tray` (SNI tray icon
  for the dropdown), `sway-theme-sync`, `sway-multimonitor.pl` (per-monitor
  workspace daemon), KDE Connect, and the host-specific fragment
  (`scripts/autostart/<hostname>.sh`).

`xss-lock`, `xautolock`, `xset`, `picom`, `dunst`, `snixembed` and
are X11-only and are not started; their roles are handled by `swayidle`,
`swaylock`, `swaybg`, `mako`, Waybar's tray and the unified `kitty-dropdown`
project (which runs natively on Sway).

## Screenshots (`scripts/sway-scrot`)

`grim` + `slurp` + `swaymsg` + `wl-copy`, ported from `i3-scrot.sh`:

| Key | Mode |
|-----|------|
| `Print` | all outputs (`-d`) |
| `$mod+Print` | focused window (`-w`) |
| `$mod+Shift+Print` | select region (`-s`) |

Supported options: `-d/--desk` (all outputs), `-m/--monitor` (focused),
`-o/--choose-monitor` (slurp output picker), `-w/--window` (focused window),
`-s/--select` (region), `-c/--clipboard` (copy only; legacy `-dc/-mc/-wc/-sc`
aliases), `-C/--copy` (save + copy), `--delay N`. Files are saved to
`shot_dir` from `scripts/sway-scrot.conf` (default
`~/Pictures/Screenshots`) as `Screenshot-YYYY-MM-DD-HH-MM-SS.png` and
announced with `notify-send`.

## Dropdown terminal

`$mod+F12` runs `~/.local/bin/kitty-dropdown --toggle`, the unified
kitty-dropdown project (also used on niri, Plasma and i3). It keeps the kitty
process as a hidden single-instance server between toggles, so the shell
session persists. `windowrules.conf` floats it; the backend positions it at
100% of the focused monitor width × 85% of its height anchored at the
monitor's top-left, matching the niri/i3 dropdown geometry.
`kitty-dropdown --tray` is a Qt StatusNotifierItem tray indicator (started
with `exec-after-sni`): left-click toggles the dropdown and the icon dot
reflects visible/hidden/stopped state.
The `toggle-tmux` script (`$mod+F9/F10/F11`, `$mod+grave`) was ported to
`SwayConnect` and matches both `app_id` and XWayland `class`.

## Other ported scripts

- `toggle-split-orientation`, `toggle-focus-parent-child`,
  `toggle-layout-notify`, `sway-window-switch`, `sway-move-workspace`,
  `sway-exit.sh`, `lock.sh`, `brightness`, `power-profiles`, `powermenu`,
  `keybindings` and the `rofi` HiDPI wrapper live in `scripts/` and use
  `swaymsg`/`SWAYSOCK`.
- `sway-exit.sh logout` runs `swaymsg exit`; `switch_user` uses
  `dm-tool switch-to-greeter` or terminates the session.
- `lock.sh` runs `swaylock-effects` with the generated
  `~/.config/sway/swaylock/config` (blur/vignette/clock, theme colours).
- `brightness` uses `brightnessctl` (override device with `BRIGHTNESS_DEVICE`).
- `rofi` wrapper injects `-dpi 192` only on `blackslate`, as in i3.

## Not ported / differences from i3

- `picom` compositor toggle: Sway is a compositor, no equivalent needed.
- `xkill` (`$mod+Ctrl+q`): no Wayland equivalent; use `$mod+q` (kill) or
  `swaymsg kill`.
- `morc_menu` (`$mod+z`) and `i3-dmenu-desktop`: X11/dmenu based; use
  `$mod+space` / `$mod+d` rofi drun.
- `redshift-gtk`: X11 RandR; skipped on Sway (gammastep is the Wayland
  equivalent if wanted later).
- `trayxeyes` and the i3-native kitty-dropdown XEmbed tray: not started;
  Waybar's tray handles SNI, and `xembedsniproxy` bridges legacy XEmbed
  icons.
- i3's `i3exit.sh switch_user` and `dunst`/`i3bar` are replaced as described
  above.
