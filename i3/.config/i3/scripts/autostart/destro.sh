#!/bin/sh
# Host-specific i3 autostart for destro.
# Sourced from ../autostart-host.sh; helpers have() and is_running() are in scope.

# Discord: start minimized in the tray. Guard against a second copy when i3 is
# restarted (exec in autostart.conf runs again on a full restart, not on reload).
if is_running Discord || is_running discord; then
    :
elif have discord; then
    discord --start-minimized >/dev/null 2>&1 &
fi

# Drop-down terminal is now i3-kitty-dropdown, started on demand by the
# $mod+F12 binding in menu.conf; its tray service lives in autostart.conf.
# Yakuake disabled:
# if is_running yakuake; then
#     :
# elif have yakuake; then
#     yakuake >/dev/null 2>&1 &
# fi

# Other host-specific extras (examples, keep as needed):
# nitrogen --restore &
