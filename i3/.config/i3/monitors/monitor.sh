#!/bin/sh
# Default fallback: auto-detect monitor count and configure accordingly
#   1 monitor  -> primary at preferred mode
#   2 monitors -> side by side, primary on the left
#   3 monitors -> HDMI portrait on the left, two DisplayPorts stacked to its right
#   4+         -> first monitor primary, rest off

XRANDR=/usr/bin/xrandr

CONNECTED=$($XRANDR --query | awk '/ connected/ {print $1}')
COUNT=$(printf '%s\n' "$CONNECTED" | grep -c .)

# First (normally preferred) mode reported for an output
first_mode() {
    $XRANDR --query | awk -v p="$1" '
        $1 == p { found = 1; next }
        found && /^[[:space:]]+[0-9]+x[0-9]+/ { print $1; exit }
    '
}

if [ "$COUNT" -eq 0 ]; then
    exit 0
elif [ "$COUNT" -eq 1 ]; then
    $XRANDR --output "$CONNECTED" --auto --primary
elif [ "$COUNT" -eq 2 ]; then
    PRIMARY=$(printf '%s\n' "$CONNECTED" | head -n1)
    SECOND=$(printf '%s\n' "$CONNECTED" | tail -n1)
    MODE=$(first_mode "$PRIMARY")
    [ -z "$MODE" ] && MODE="1920x1080"
    SMODE=$(first_mode "$SECOND")
    [ -z "$SMODE" ] && SMODE="$MODE"
    $XRANDR \
        --output "$PRIMARY" --mode "$MODE" --pos 0x0 --rotate normal --primary \
        --output "$SECOND" --mode "$SMODE" --pos "${MODE%%x*}x0" --rotate normal
elif [ "$COUNT" -eq 3 ]; then
    HDMI=$(printf '%s\n' "$CONNECTED" | grep -E '^HDMI' | head -n1)
    # Higher-numbered DisplayPort is the top panel (matches the niri layout)
    DPS=$(printf '%s\n' "$CONNECTED" | grep -E '^(DP|DisplayPort)' | sort -rV)
    DP_TOP=$(printf '%s\n' "$DPS" | sed -n 1p)
    DP_BOT=$(printf '%s\n' "$DPS" | sed -n 2p)

    if [ -n "$HDMI" ] && [ -n "$DP_TOP" ] && [ -n "$DP_BOT" ]; then
        HMODE=$(first_mode "$HDMI"); [ -z "$HMODE" ] && HMODE=1920x1080
        TMODE=$(first_mode "$DP_TOP"); [ -z "$TMODE" ] && TMODE=1920x1080
        BMODE=$(first_mode "$DP_BOT"); [ -z "$BMODE" ] && BMODE=1920x1080
        # Rotating the HDMI output swaps its logical width and height
        PORTRAIT_W=${HMODE#*x}
        PORTRAIT_H=${HMODE%%x*}
        TOP_H=${TMODE#*x}
        BOT_H=${BMODE#*x}
        # Bottom-align the portrait panel with the stacked pair
        Y=$(( TOP_H + BOT_H - PORTRAIT_H ))
        [ "$Y" -lt 0 ] && Y=0
        $XRANDR \
            --output "$HDMI" --mode "$HMODE" --pos "0x${Y}" --rotate right \
            --output "$DP_TOP" --mode "$TMODE" --pos "${PORTRAIT_W}x0" --rotate normal \
            --output "$DP_BOT" --mode "$BMODE" --pos "${PORTRAIT_W}x${TOP_H}" --rotate normal --primary
    else
        PRIMARY=$(printf '%s\n' "$CONNECTED" | head -n1)
        $XRANDR --output "$PRIMARY" --auto --primary
        printf '%s\n' "$CONNECTED" | tail -n +2 | while read -r out; do
            $XRANDR --output "$out" --off
        done
    fi
else
    PRIMARY=$(printf '%s\n' "$CONNECTED" | head -n1)
    $XRANDR --output "$PRIMARY" --auto --primary
    printf '%s\n' "$CONNECTED" | tail -n +2 | while read -r out; do
        $XRANDR --output "$out" --off
    done
fi
