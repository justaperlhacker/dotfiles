#!/bin/sh
# Host-specific Sway autostart for destro.
# Sourced from ../autostart-host.sh; helpers have() and is_running() are in scope.

# Discord: start minimized in the tray. Guard against a second copy.
if is_running Discord || is_running discord; then
    :
elif have discord; then
    discord --start-minimized >/dev/null 2>&1 &
fi

# Other host-specific extras (examples, keep as needed):
# gammastep >/dev/null 2>&1 &

# OpenCode service tray indicator: wait for Waybar's StatusNotifierWatcher
# before launching the Qt tray app, matching the niri destro autostart.
if [ -x "$HOME/.local/bin/opencode-service-tray" ]; then
    start_bg "$HOME/.config/sway/scripts/exec-after-sni" "$HOME/.local/bin/opencode-service-tray"
fi
