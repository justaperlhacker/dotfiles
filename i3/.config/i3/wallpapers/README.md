# i3 wallpapers

Default mode sources:

- **dark**: `26342.jpg`
- **light**: `mountain-lake.jpg`

`i3-theme-sync` calls `scripts/fehbg <dark|light>` when the mode changes, and
`monitors/select-monitor.sh` sets the initial wallpaper at login.

## Selecting a wallpaper

```sh
~/.config/i3/scripts/i3-switch-wallpaper dark
~/.config/i3/scripts/i3-switch-wallpaper light
```

From i3, **$mod+Shift+w** opens the rofi picker (mode, then image). The same
rofi flow from a terminal:

```sh
~/.config/i3/scripts/i3-switch-wallpaper --rofi
```

The script uses `fzf` (with a `chafa` preview) to pick an image, then
regenerates the current host's per-monitor images:

```text
wallpapers/<hostname>/<mode>/landscape.jpg
wallpapers/<hostname>/<mode>/portrait.jpg
wallpapers/<hostname>/<mode>/source
```

The previous outputs are kept as `*.bak`. If the selected mode is the current
mode, the wallpaper is applied immediately. Use `--file PATH` to skip fzf.
The selected source path is recorded in `<host>/<mode>/source`.

Image lookup order:

1. `wallpapers/<hostname>/sources/` — host-specific candidates
2. `wallpapers/sources/` — shared candidates for all hosts
3. `wallpapers/` — default fallback

So a host without its own `sources/` folder falls back to the shared
`sources/` folder or the top-level wallpapers directory. The generated images
use the live monitor sizes when `xrandr` can report them (defaults:
1920x1080 landscape, 1080x1920 portrait).

Per-host, per-monitor images (the `destro` layout: portrait HDMI left + two
stacked DisplayPorts right):

- `destro/dark/landscape.jpg` — 1920x1080
- `destro/dark/portrait.jpg` — 1080x1920
- `destro/light/landscape.jpg` — 1920x1080
- `destro/light/portrait.jpg` — 1080x1920

The landscape image is the full wallpaper scaled to the monitor resolution.
The portrait image is a centered crop. The initial dark portrait uses the
mirrored `26342-left.jpg` so its light side meets the right-hand monitors.

Regenerate manually if needed:

```sh
# light
magick mountain-lake.jpg -resize 1920x1080^ -gravity center -crop 1920x1080+0+0 +repage -quality 99 destro/light/landscape.jpg
magick mountain-lake.jpg -resize x1920^   -gravity center -crop 1080x1920+0+0 +repage -quality 99 destro/light/portrait.jpg

# dark
magick 26342.jpg -resize 1920x1080^ -gravity center -crop 1920x1080+0+0 +repage -quality 99 destro/dark/landscape.jpg
magick ~/Pictures/Wallpapers/26342-left.jpg -resize x1920^ -gravity center -crop 1080x1920+0+0 +repage -quality 99 destro/dark/portrait.jpg
```
