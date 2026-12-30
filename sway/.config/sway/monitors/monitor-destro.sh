#!/bin/sh
# Destro desktop: three monitors, Sway (Wayland DRM) output names.
#
# Mirrors the niri layout in ~/.config/niri/dms/outputs.kdl:
#   HDMI-A-2 (Acer)      1920x1080 portrait at 0,240     (transform 90)
#   DP-6     (ASUS)      1920x1080 at 1080,0             (top)
#   DP-4     (ASUS)      1920x1080 at 1080,1080          (bottom, primary)
#
# The native layout also lives in monitors/outputs/destro.conf so it survives
# swaymsg reload; keep both in sync.
#
# Xorg names the amdgpu connectors one lower than sway/niri:
#   niri/sway HDMI-A-2 -> xrandr HDMI-A-1
#   niri/sway DP-6     -> xrandr DisplayPort-5 (top panel, serial ...029098)
#   niri/sway DP-4     -> xrandr DisplayPort-3 (bottom panel, serial ...029402)

swaymsg output HDMI-A-2 mode 1920x1080 transform 90 position 0 240
swaymsg output DP-6 mode 1920x1080 transform normal position 1080 0
swaymsg output DP-4 mode 1920x1080 transform normal position 1080 1080
swaymsg output HDMI-A-2 enable
swaymsg output DP-6 enable
swaymsg output DP-4 enable
swaymsg focus output DP-4
