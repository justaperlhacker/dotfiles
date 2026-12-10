#!/bin/sh
# Destro desktop: three monitors.
#
# Mirrors the niri layout in ~/.config/niri/dms/outputs.kdl:
#   HDMI-A-1 (Acer)      1080x1920 portrait at 0,240 (bottom-aligned)
#   DisplayPort-5 (ASUS) 1920x1080 at 1080,0    (top)
#   DisplayPort-3 (ASUS) 1920x1080 at 1080,1080 (bottom, primary)
#
# Xorg names the amdgpu connectors one lower than niri/kernel:
#   niri HDMI-A-2 -> xrandr HDMI-A-1
#   niri DP-6     -> xrandr DisplayPort-5  (top panel, serial ...029098)
#   niri DP-4     -> xrandr DisplayPort-3  (bottom panel, serial ...029402)
/usr/bin/xrandr \
  --output HDMI-A-1 --mode 1920x1080 --pos 0x240 --rotate right \
  --output DisplayPort-5 --mode 1920x1080 --pos 1080x0 --rotate normal \
  --output DisplayPort-3 --mode 1920x1080 --pos 1080x1080 --rotate normal --primary
