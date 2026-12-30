#!/bin/sh
# Default fallback: arrange active outputs side by side in a row.
#
# Sway enables outputs at their preferred mode automatically; this script
# reads the current modes and places outputs left to right, focusing the
# first output as the primary workspace set.

set -eu

OUTPUTS=$(swaymsg -t get_outputs -r | jq -r '
  [.[] | select(.active)]
  | sort_by(.name)
  | .[]
  | "\(.name) \(.current_mode.width) \(.current_mode.height)"')

[ -n "$OUTPUTS" ] || exit 0

X=0
FIRST=""
while read -r name w h; do
    [ -n "$name" ] || continue
    swaymsg output "$name" mode "${w}x${h}" position "$X" 0 >/dev/null
    [ -z "$FIRST" ] && FIRST="$name"
    X=$((X + w))
done <<EOF
$OUTPUTS
EOF

[ -n "$FIRST" ] && swaymsg focus output "$FIRST" >/dev/null 2>&1 || true
exit 0
