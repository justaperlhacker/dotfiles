#!/bin/sh
# Hyprland session autostart.
#
# Ordering-sensitive startup for the standalone Hyprland + Waybar stack lives
# here; config/autostart.lua only spawns this script. The KDE pieces mirror the
# niri session: session environment export, SDDM/PAM KWallet unlock, KDE
# Connect and the XEmbed->SNI tray bridge.
#
# Safe to re-run: already-running processes and one-shot session actions are
# skipped. Startup log: ~/.local/state/hypr/autostart.log

self=$0
[ -L "$self" ] && self=$(readlink -f "$self")

uid=$(id -u)
runtime=${XDG_RUNTIME_DIR:-/tmp}
logdir=${XDG_STATE_HOME:-$HOME/.local/state}/hypr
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
marker()     { echo "$runtime/hyprland-autostart.$uid.$1"; }
done_once()  { [ -e "$(marker "$1")" ]; }
mark_done()  { : > "$(marker "$1")"; }

# Start CMD in the background with this script's lock fd closed, so long-lived
# children do not keep the lock after this script exits.
start_bg() { "$@" 9>&- & }

start_once() {
    _start_name=$1
    shift
    if is_running "$_start_name"; then
        log "$_start_name already running; skipping"
        return 0
    fi
    start_bg "$@"
}

wait_for_bus() {
    _wait_name=$1
    _wait_tries=${2:-50}
    _wait_interval=${3:-0.2}
    _wait_i=0

    if ! have busctl; then
        log "busctl not found; cannot wait for $_wait_name"
        return 1
    fi

    while [ "$_wait_i" -lt "$_wait_tries" ]; do
        if busctl --user --no-pager status "$_wait_name" >/dev/null 2>&1; then
            return 0
        fi
        _wait_i=$((_wait_i + 1))
        sleep "$_wait_interval"
    done
    log "timed out waiting for bus name $_wait_name"
    return 1
}

# --- one instance at a time ------------------------------------------------
if have flock; then
    exec 9>"$runtime/hyprland-autostart.$uid.lock"
    flock -n 9 || {
        log "another instance is running; exiting"
        exit 0
    }
fi

log "starting"

# --- session environment ---------------------------------------------------
# Hyprland imports a subset itself, but push everything (KDE session identity,
# PAM_KWALLET5_LOGIN, portal variables) to systemd and D-Bus activation before
# anything else starts. This must complete before D-Bus activated services or
# xdg-desktop-portal load their configuration based on XDG_CURRENT_DESKTOP.
if have dbus-update-activation-environment; then
    dbus-update-activation-environment --systemd --all ||
        log "dbus-update-activation-environment failed"
fi

# --- KWallet: unlock via the password stashed by SDDM's pam_kwallet5.so ----
# pam_kwallet5.so starts the PAM instance of ksecretd at login and passes it
# the key derived from the login password. pam_kwallet_init must run once in
# the session to hand that instance the session environment; it then owns
# org.freedesktop.impl.portal.desktop.kwallet (the Secret portal backend) and
# org.kde.secretservicecompat. Do NOT start kwalletd6 here: it is only the
# D-Bus compatibility shim and has no access to the PAM key.
if done_once wallet; then
    log "wallet already handled this session; skipping"
else
    pam_socket=${PAM_KWALLET5_LOGIN:-}
    if [ -n "$pam_socket" ] && [ -S "$pam_socket" ] &&
        [ -x /usr/lib/pam_kwallet_init ]; then
        if /usr/lib/pam_kwallet_init; then
            log "handed session environment to PAM ksecretd"
        else
            log "pam_kwallet_init failed"
        fi
    else
        log "PAM_KWALLET5_LOGIN socket unavailable; skipping wallet unlock"
    fi

    # Wait for the PAM ksecretd instance to claim the wallet bus name before
    # anything can D-Bus activate a non-PAM ksecretd without the key.
    if wait_for_bus org.freedesktop.impl.portal.desktop.kwallet 25; then
        # D-Bus activate the KWallet compatibility shim (Brave with
        # --password-store=kwallet and legacy KDE apps talk to ksecretd via
        # it; the PAM-backed ksecretd is already serving the bus name).
        if have busctl; then
            busctl --user --no-pager call org.kde.kwalletd6 \
                /modules/kwalletd6 org.kde.KWallet isOpen s kdewallet \
                >/dev/null 2>&1 || true
        fi
        mark_done wallet
    else
        log "PAM ksecretd did not claim the wallet bus name"
    fi
fi

# --- XDG Desktop Portal ----------------------------------------------------
# Start the portal now that the environment is exported and PAM ksecretd owns
# the wallet bus name (so probing the Secret portal cannot activate a non-PAM
# ksecretd). This makes it pick the shared portal configs for
# XDG_CURRENT_DESKTOP=Hyprland:KDE:gnome and bring up the KDE backend at login,
# as in niri.
if have systemctl; then
    systemctl --user start xdg-desktop-portal.service >/dev/null 2>&1 ||
        log "could not start xdg-desktop-portal.service; relying on D-Bus activation"
fi

# --- desktop stack ---------------------------------------------------------
# Wallpaper, bar, notifications, tray applets, volume OSD, polkit and idle.
start_once swaybg swaybg -o "*" -i /usr/share/wallpapers/cachyos-wallpapers/Skyscraper.png -m fill
start_once waybar waybar
start_once mako mako
start_once nm-applet nm-applet --indicator
start_once blueman-applet blueman-applet

if ! is_pending "$HOME/.config/hypr/scripts/wob-start"; then
    start_bg "$HOME/.config/hypr/scripts/wob-start"
fi

if ! is_pending "/usr/lib/polkit-kde-authentication-agent-1"; then
    start_bg /usr/lib/polkit-kde-authentication-agent-1
fi

# Lock after 5 minutes idle and before sleeping.
start_once swayidle swayidle -w timeout 300 "swaylock -f" before-sleep "swaylock -f"

# --- KDE services shared with niri ----------------------------------------
# KDE Connect: niri starts this through xdg-desktop-autostart.target, which
# Hyprland does not pull in. Start the same generated XDG autostart unit so it
# lives in app.slice and stops with graphical-session.target.
if have kdeconnectd && ! is_running kdeconnectd; then
    if have systemctl &&
        systemctl --user start app-org.kde.kdeconnect.daemon@autostart.service \
            >/dev/null 2>&1; then
        log "started KDE Connect via XDG autostart unit"
    else
        log "starting kdeconnectd directly"
        start_bg kdeconnectd
    fi
fi

# XEmbed -> SNI tray bridge for legacy X11 tray icons (Wine etc., same as the
# xembedsniproxy.service niri runs). Hyprland's Xwayland stays up for the whole
# session, so the proxy does not need a restart-on-crash unit here. Wait for
# Xwayland first; xset is itself an X client so it also triggers Xwayland.
if have xembedsniproxy && ! is_running xembedsniproxy; then
    i=0
    while [ "$i" -lt 25 ] && ! xset q >/dev/null 2>&1; do
        i=$((i + 1))
        sleep 0.2
    done
    if xset q >/dev/null 2>&1; then
        start_bg xembedsniproxy
        log "started xembedsniproxy"
    else
        log "Xwayland unavailable; skipped xembedsniproxy"
    fi
fi

log "startup complete"
