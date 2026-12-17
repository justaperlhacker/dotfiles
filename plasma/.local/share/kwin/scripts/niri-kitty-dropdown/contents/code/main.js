/*
 * niri-kitty-dropdown -- KWin global shortcut for the kitty dropdown terminal.
 *
 * KWin scripts cannot spawn processes, so SUPER+F12 asks systemd to start the
 * on-demand toggle unit, which runs `niri-kitty-dropdown --toggle`.
 */
registerShortcut(
    "Niri Kitty Dropdown: Toggle",
    "Toggle the kitty dropdown terminal",
    "Meta+F12",
    function () {
        callDBus(
            "org.freedesktop.systemd1",
            "/org/freedesktop/systemd1",
            "org.freedesktop.systemd1.Manager",
            "StartUnit",
            "niri-kitty-dropdown-toggle.service",
            "replace"
        );
    }
);
