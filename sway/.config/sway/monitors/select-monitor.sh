#!/bin/sh
# Select monitor layout based on hostname, then set the wallpaper.
#
# The wallpaper is set here (not in parallel from autostart) so that swaybg
# sees the final monitor layout and assigns per-monitor images correctly.

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
HOST="$(hostname)"

case "$HOST" in
    blackslate)
        "$SCRIPT_DIR/monitor-blackslate.sh"
        ;;
    destro)
        "$SCRIPT_DIR/monitor-destro.sh"
        ;;
    *)
        "$SCRIPT_DIR/monitor.sh"
        ;;
esac

# Give sway a moment to apply layout changes before placing the wallpaper.
sleep 0.3

# Set the wallpaper after the outputs have been rearranged. Pass the scheduled
# mode so the initial wallpaper matches the theme even if sway-theme-sync has
# not applied it yet.
MODE=$("$SCRIPT_DIR/../scripts/sway-theme-sync" --get-mode 2>/dev/null) || MODE=
exec "$SCRIPT_DIR/../scripts/sway-fehbg" "$MODE"
