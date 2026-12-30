# i3 configuration

## Theme system

The active theme is `themes/active` (a generated symlink, gitignored).
`appearance.conf` includes `themes/active/i3.conf`, which provides both the
client colours and the `$i3bar_*` variables used by `bar.conf`. This means the
i3bar palette follows the selected theme.

`switch-theme` updates the symlink and the rofi/dunst themes, then reloads i3.
It writes these generated, gitignored runtime files:

- `themes/active`
- `rofi/theme-active.rasi`
- `dunst/dunstrc.active`

The tracked `rofi/config.rasi` and `dunst/dunstrc` are stable bases; they are
not rewritten on every switch.

## Automatic light/dark mode

`i3-theme-sync` reads KDE NightTime's sunrise/sunset schedule over D-Bus and
applies it to i3, i3bar, rofi, dunst, GTK, KDE/Qt, kitty, Ghostty and the
wallpaper. It is started only from i3's autostart. There is no systemd user
unit or XDG autostart entry for it; the daemon also exits if
`i3-msg -t get_version` fails, so it cannot start itself in a niri or Plasma
session.

The automatic theme pair is configured in `theme-sync.conf`:

```ini
DARK=gruvbox
LIGHT=gruvbox-light
```

Wallpapers follow the same mode. `scripts/fehbg <dark|light>` selects the
per-host images in `wallpapers/<hostname>/<mode>/`:
`26342.jpg` is the dark source and `mountain-lake.jpg` is the light source
(see `wallpapers/README.md`). The initial wallpaper is set by
`monitors/select-monitor.sh` after the monitor layout is applied. Run
`scripts/i3-switch-wallpaper [dark|light]` to choose a new source with fzf
and regenerate that host's images; **$mod+Shift+w** opens the same picker in
rofi.

Environment variables `I3_DARK_THEME` and `I3_LIGHT_THEME` override those
values (useful for testing). If the KDE daemon cannot provide a schedule, the
script falls back to the `[Times]` values in `~/.config/knighttimerc`.

The running daemon re-reads `theme-sync.conf` on every poll. If you change it
while the session is active, the current mode is re-applied with the new theme
within 60 seconds. To apply immediately, run `i3-theme-sync --mode dark` or
`i3-theme-sync --mode light`.

The i3 themes do not ship GTK or KDE/Qt palettes, so the sync uses Breeze
Dark/Light for applications. The i3, i3bar, rofi, dunst and terminal palettes
come from the selected theme (`gruvbox` / `gruvbox-light` by default).

Useful commands:

```sh
i3-theme-sync --get-mode            # current dark/light decision
i3-theme-sync --mode dark           # force the configured dark theme
i3-theme-sync --mode light          # force the configured light theme
i3-theme-sync --theme gruvbox      # apply one theme manually
i3-theme-sync --once                # apply the current mode and exit
```

The sync restarts `knighttimed` after starting the GeoClue demo agent, so KDE
uses its cached location and real sunrise/sunset instead of the 06:00/18:00
timed fallback. Logs live in `~/.local/state/i3-theme-sync/log`.

## Manual theme picker (fzf)

`i3-theme-picker` lists the available i3 themes in fzf and applies the selected
theme to i3, i3bar, rofi, dunst, kitty and Ghostty:

```sh
i3-theme-picker
i3-theme-picker --list
```

If `themes/<name>/mode` exists (`dark` or `light`), the picker also applies the
matching GTK/KDE palette. Manual selection does not change the scheduled-mode
state, so the automatic pair is applied again at the next sunrise/sunset
transition. To make a manual choice permanent, put it in `theme-sync.conf`.

## GitHub themes

Two GitHub Primer themes are included:

- `github-dark` — canvas `#0d1117`, foreground `#e6edf3`, accent `#58a6ff`
- `github-light` — canvas `#ffffff`, foreground `#24292f`, accent `#0969da`

Each theme has:

- `themes/<name>/i3.conf` — client colours and i3bar variables
- `themes/<name>/rofi.rasi`
- `themes/<name>/dunst.conf`
- `themes/<name>/mode` — `dark` or `light` (used by the picker for GTK/KDE)
- `themes/<name>/kitty.conf` — kitty palette (optional)
- `themes/<name>/ghostty.conf` — Ghostty palette (optional)

`i3-theme-sync` writes the active terminal palettes into the shared session
overrides (`~/.config/kitty/theme-session.d/active.conf` and
`~/.config/ghostty/theme-session.conf`) from the active theme's
`kitty.conf` and `ghostty.conf`.

## Adding a theme

1. Create `themes/<name>/i3.conf` with the `client.*` colours and the
   `$i3bar_*` variables (see an existing theme for the full list).
2. Optionally add `rofi.rasi`, `dunst.conf`, and a `mode` file containing
   `dark` or `light`.
3. Optionally add a kitty palette at `themes/<name>/kitty.conf` and a
   Ghostty theme at `themes/<name>/ghostty.conf`.
4. Apply it with `switch-theme <name>` or `i3-theme-picker`.
5. To use it in automatic mode, set it as `DARK` or `LIGHT` in
   `theme-sync.conf`.

## Keyboard

`scripts/set-keymap` applies the same remap as niri and Plasma: Caps Lock is an
additional Left Ctrl and Right Alt is an additional Left Super. It feeds the
keymap through `xkbcomp` with `~/.config/xkb` on the include path because
`setxkbmap` does not forward its `-I` option to `xkbcomp`.

`scripts/xset-keyboard` sets the keyboard repeat rate (300 ms delay, 50 Hz) and
turns the X bell off. It runs from `autostart.conf` with `exec_always`, so
`i3-msg reload` also re-applies the settings.

## Dropdown terminal

`$mod+F12` runs `~/.local/bin/kitty-dropdown --toggle`, the unified
kitty-dropdown project (niri, Plasma, i3 and Sway). The kitty process stays
hidden between toggles, so the shell survives, and i3 places the floating
window on the focused workspace using the workspace rect (which excludes
i3bar).

The tray service is started from `autostart.conf`. On i3 it is a small native
X11 XEmbed helper built by the project's `install.sh` and hosted directly by
i3bar without Qt, D-Bus or `snixembed`. Yakuake is disabled in `menu.conf` and
`scripts/autostart/destro.sh`; its window rules remain for anyone who launches
it manually.

The tray helper is a few megabytes of RSS. On a machine where even that is
unwanted, set `KITTY_DROPDOWN_NO_TRAY=1` for the tray command (or omit the
autostart line); `$mod+F12` still works.

The application's source lives outside this repository at
`~/shared/dev/kitty-dropdown` (on the shared NFS mount). The dotfiles
`kitty-dropdown` package supplies the `~/.local/bin/kitty-dropdown` wrapper;
the project's `install.sh` copies the Python package to
`~/.local/lib/kitty-dropdown` and builds the native tray helper into
`~/.local/bin/kitty-dropdown-tray`. Re-run `install.sh` there to update the
installed package and helper. Logs are under
`~/.local/state/kitty-dropdown/`.

## Host-specific autostart

`autostart.conf` calls `scripts/autostart-host.sh`, which sources
`scripts/autostart/<hostname>.sh` (short hostname first, then the full one).
Fragments are sourced, and long-lived programs must be backgrounded:

```sh
# scripts/autostart/destro.sh
discord --start-minimized >/dev/null 2>&1 &
# yakuake >/dev/null 2>&1 &   # disabled; $mod+F12 uses kitty-dropdown
```

`destro.sh` starts Discord; its old Yakuake startup is commented out because
`$mod+F12` now uses kitty-dropdown. `blackslate.sh` is deliberately empty
to keep the memory-constrained host minimal. Put anything only one machine
needs in its fragment instead of the shared `autostart.conf`.
