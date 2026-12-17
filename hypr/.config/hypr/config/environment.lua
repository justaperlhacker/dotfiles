-- Session environment: Wayland hints and KDE/Qt theming for existing apps.

hl.env("XCURSOR_THEME", "breeze_cursors")
hl.env("XCURSOR_SIZE", "24")
hl.env("HYPRCURSOR_SIZE", "24")
hl.env("QT_CURSOR_SIZE", "24")
hl.env("TERMINAL", TERMINAL)
hl.env("ELECTRON_OZONE_PLATFORM_HINT", "auto")

-- XDG_CURRENT_DESKTOP contains Hyprland, KDE and gnome so the shared portal
-- config picks hyprland for ScreenCast/Screenshot and KDE/GTK for the rest.
hl.env("XDG_CURRENT_DESKTOP", "Hyprland:KDE:gnome")
hl.env("KDE_SESSION_VERSION", "6")
hl.env("KDE_FULL_SESSION", "true")
hl.env("QT_QPA_PLATFORMTHEME", "kde")
hl.env("QT_STYLE_OVERRIDE", "Breeze")
hl.env("QT_QPA_PLATFORM", "wayland;xcb")
