#!/bin/sh
# Blackslate laptop: internal eDP-1 at native resolution with HiDPI (scale 2).
swaymsg output eDP-1 mode 2736x1824 scale 2 transform normal position 0 0
swaymsg output eDP-1 enable
for out in HDMI-A-1 DisplayPort-3 DisplayPort-4 DisplayPort-5 DP-1 DP-2 DP-3; do
    swaymsg output "$out" disable 2>/dev/null || true
done
swaymsg focus output eDP-1
