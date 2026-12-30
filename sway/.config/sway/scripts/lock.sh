#!/bin/sh
# Lock the Sway session. swaylock reads ~/.config/sway/swaylock/config, which
# is generated from the active theme by sway-theme-apply.
exec swaylock -f -C "$HOME/.config/sway/swaylock/config" "$@"
