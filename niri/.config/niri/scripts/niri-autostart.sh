#!/bin/sh
# Common niri autostart.
#
# Every ordering-sensitive startup step lives here; config.kdl only spawns this
# script. Cross-process waits use the helpers in ./wait-lib.sh.
#
# Host-specific startup lives in ./autostart/<hostname>.sh, e.g.
#   autostart/destro.sh
# It is sourced (not executed), so it shares this environment, and it is
# optional: if no matching file exists nothing extra is run.
#
# Safe to re-run: already-running processes and one-shot session actions are
# detected and skipped.

self=$0
[ -L "$self" ] && self=$(readlink -f "$self")
script_dir=$(unset CDPATH; cd -- "$(dirname -- "$self")" && pwd -P)

. "$script_dir/wait-lib.sh"

uid=$(id -u)
runtime=${XDG_RUNTIME_DIR:-/tmp}
logdir=${XDG_STATE_HOME:-$HOME/.local/state}/niri
logfile=$logdir/autostart.log
mkdir -p "$logdir" 2>/dev/null

log() {
    _log_line="$(date '+%F %T') ${0##*/}: $*"
    printf '%s\n' "$_log_line" >&2
    printf '%s\n' "$_log_line" >> "$logfile" 2>/dev/null
}
have()       { command -v "$1" >/dev/null 2>&1; }
is_running() { pgrep -u "$uid" -x "$1" >/dev/null 2>&1; }
is_pending() { pgrep -u "$uid" -f "$1" >/dev/null 2>&1; }
marker()     { echo "$runtime/niri-autostart.$uid.$1"; }
done_once()  { [ -e "$(marker "$1")" ]; }
mark_done()  { : > "$(marker "$1")"; }

# Start CMD in the background with this script's lock fd closed, so long-lived
# children don't keep the lock after this script exits.
start_bg() { "$@" 9>&- & }

# Convenience for host fragments: start_once NAME CMD...
start_once() {
    _start_name=$1
    shift
    if is_running "$_start_name"; then
        log "$_start_name already running; skipping"
        return 0
    fi
    start_bg "$@"
}

# --- one instance at a time ------------------------------------------------
if command -v flock >/dev/null 2>&1; then
    exec 9>"$runtime/niri-autostart.$uid.lock"
    flock -n 9 || {
        log "another instance is running; exiting"
        exit 0
    }
fi

log "starting"

# --- session environment ---------------------------------------------------
# systemd units get this from environment.d and niri.service.d before niri
# starts; this covers services activated through the D-Bus daemon instead.
if have dbus-update-activation-environment; then
    dbus-update-activation-environment --systemd \
        XDG_CURRENT_DESKTOP=niri:KDE:gnome \
        KDE_SESSION_VERSION=6 \
        KDE_FULL_SESSION=true \
        QT_QPA_PLATFORMTHEME=kde \
        QT_STYLE_OVERRIDE=Breeze
fi

# --- restart portals once niri exports Mutter.ScreenCast --------------------
# Fixes the startup race that otherwise leaves screencasting (OBS) with a
# black screen / no source picker. The main portal must be restarted too:
# after a niri restart without a fresh login it can still be the old process,
# started without XDG_CURRENT_DESKTOP, so it never loads niri-portals.conf
# and never exposes org.freedesktop.portal.ScreenCast.
#
# Key the marker to this niri instance: XDG_RUNTIME_DIR survives niri
# restarts, so a per-login marker would skip the restart and leave the stale
# portal running. At most once per niri instance.
niri_instance=${NIRI_SOCKET##*/}
if done_once "screencast.$niri_instance"; then
    log "screencast portal restart already scheduled; skipping"
else
    mark_done "screencast.$niri_instance"
    (
        exec 9>&-
        wait_for_bus org.gnome.Mutter.ScreenCast 150 &&
            {
                systemctl --user restart xdg-desktop-portal-gnome.service ||
                    pkill -f xdg-desktop-portal-gnome
            } &&
            {
                systemctl --user restart xdg-desktop-portal.service ||
                    pkill -f '/usr/lib/xdg-desktop-portal$'
            } &&
            wait_for_bus org.freedesktop.impl.portal.desktop.gnome 150 &&
            [ "$(busctl --user --no-pager get-property \
                org.freedesktop.portal.Desktop \
                /org/freedesktop/portal/desktop \
                org.freedesktop.portal.ScreenCast version 2>/dev/null)" ] &&
            log "restarted xdg-desktop-portal with ScreenCast support"
    ) &
fi

# --- KWallet: unlock via the password stashed by SDDM's pam_kwallet5.so ----
if done_once wallet; then
    log "wallet already handled this session; skipping"
else
    # isOpen also D-Bus-activates kwalletd6 when available.
    if have busctl &&
        [ "$(busctl --user --no-pager call org.kde.kwalletd6 \
            /modules/kwalletd6 org.kde.KWallet isOpen s kdewallet 2>/dev/null)" = "b true" ]; then
        log "wallet already open; skipping unlock"
        mark_done wallet
    else
        if ! have busctl ||
            ! busctl --user status org.kde.kwalletd6 >/dev/null 2>&1; then
            have kwalletd6 && start_bg kwalletd6
        fi

        if wait_for_bus org.kde.kwalletd6 25; then
            if [ -x /usr/lib/pam_kwallet_init ] && /usr/lib/pam_kwallet_init; then
                mark_done wallet
            fi
        else
            log "kwalletd6 not on bus; skipping pam_kwallet_init"
        fi
    fi
fi

# --- X11 settings (harmless on Wayland, needed for Xwayland apps) ----------
# xset is itself an X11 client, so this also triggers xwayland-satellite.
i=0
while [ "$i" -lt 25 ] && ! xset q >/dev/null 2>&1; do
    i=$((i + 1))
    sleep 0.2
done
if xset q >/dev/null 2>&1; then
    xset r rate 300 50
    xset b off
    xset s 480 600
    # Xwayland has no DPMS extension; the failure is expected.
    xset dpms 600 600 600 2>/dev/null
    xrdb -merge ~/.Xresources
else
    log "Xwayland unavailable; skipped xset/xrdb"
fi

# --- niri kitty dropdown tray ----------------------------------------------
# start_bg closes the autostart lock fd so the long-lived tray does not keep
# it. Start it after the bar exports its StatusNotifierWatcher: Qt's tray
# backend fails to register an icon when it initializes before the host exists
# (and only retries unreliably), which made the icon miss the first login.
# The app's tray lock makes this idempotent, and the hotkey starts the tray on
# demand too.
if [ -x "$HOME/.local/bin/niri-kitty-dropdown" ]; then
    start_bg "$script_dir/exec-after-sni" "$HOME/.local/bin/niri-kitty-dropdown"
fi

# --- host-specific extras --------------------------------------------------
# Prefer the short hostname, fall back to the full one.
for host in "$(hostname -s 2>/dev/null)" "$(hostname 2>/dev/null)"; do
    [ -n "$host" ] || continue
    host_autostart="$script_dir/autostart/$host.sh"
    if [ -r "$host_autostart" ]; then
        # shellcheck disable=SC1090
        . "$host_autostart"
        break
    fi
done

# --- DMS: show the BT 3.0-1 keyboard as connected -------------------------
# The kernel never reports this keyboard's device-initiated BR/EDR
# connections to BlueZ (commit 48adce305dc6), so Device1.Connected stays
# false while the HID link is live. Reapply the display-only DMS QML patch
# after DMS extracts its tree, then restart DMS once so the running shell
# reloads it. The patcher is idempotent and skips if DMS changed its QML.
(
    exec 9>&-
    i=0
    while [ "$i" -lt 360 ] && ! systemctl --user is-active --quiet dms.service 2>/dev/null; do
        sleep 0.25
        i=$((i + 1))
    done
    if ! systemctl --user is-active --quiet dms.service 2>/dev/null; then
        log "dms.service not active; skipping BT keyboard patch"
        exit 0
    fi

    tree=
    i=0
    while [ "$i" -lt 40 ]; do
        tree=$(ls -d "$runtime"/dms-shell/*/Services/BluetoothService.qml 2>/dev/null | head -n 1)
        [ -n "$tree" ] && break
        sleep 0.25
        i=$((i + 1))
    done
    if [ -z "$tree" ]; then
        log "DMS UI tree not found; skipping BT keyboard patch"
        exit 0
    fi

    if out=$("$script_dir/dms-bt-keyboard-patch.py" 2>&1); then
        case "$out" in
            *CHANGED*)
                log "patched DMS Bluetooth display for BT 3.0-1; restarting DMS"
                if systemctl --user restart dms.service >/dev/null 2>&1; then
                    :
                elif dms restart >/dev/null 2>&1; then
                    :
                else
                    log "failed to restart DMS after BT keyboard patch"
                fi
                ;;
            *SKIPPED*|*ERROR*)
                log "BT keyboard patch not applied: $out"
                ;;
            *)
                log "BT keyboard display patch already applied"
                ;;
        esac
    else
        log "BT keyboard patch failed: $out"
    fi
) &

log "startup complete"
