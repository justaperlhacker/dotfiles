-- Window and layer rules.

-- Floating utilities and pickers.
local floatClasses = {
    "^(org\\.pulseaudio\\.pavucontrol|pavucontrol)$",
    "^(blueman-manager)$",
    "^(xdg-desktop-portal-gtk|xdg-desktop-portal-kde|xdg-desktop-portal-hyprland)(.*)$",
    "^(hyprpolkitagent|org\\.kde\\.polkit-kde-authentication-agent-1|polkit-gnome-authentication-agent-1)$",
    "^(org\\.gnome\\.Calculator|gnome-calculator|qalculate-gtk|galculator)$",
    "^(org\\.kde\\.kwalletd6|pinentry|pinentry-qt|pinentry-gtk-2)$",
    "^(org\\.kde\\.yakuake|yakuake)$",
    "^(CachyOSHello|zenity|OneDriveGUI)$",
}

for _, class in ipairs(floatClasses) do
    hl.window_rule({ match = { class = class }, float = true })
end

-- Fallback file dialogs and the Steam self-updater.
hl.window_rule({
    name  = "float-file-dialogs",
    match = { class = "^$", title = "^(Save File|Open File|Steam - Self Updater)$" },
    float = true,
})

-- Picture-in-Picture: float, keep proportions, pin and size to a quarter screen.
hl.window_rule({
    name  = "picture-in-picture",
    match = { title = "^([Pp]icture[-\\s]?[Ii]n[-\\s]?[Pp]icture)(.*)$" },
    float             = true,
    keep_aspect_ratio = true,
    pin               = true,
    size              = { "max(monitor_w, monitor_h)*0.25", "min(monitor_w, monitor_h)*0.25" },
})

-- Steam toast notifications.
hl.window_rule({
    name  = "steam-toasts",
    match = { class = "steam", title = "^notificationtoasts_" },
    float = true,
    pin   = true,
    no_focus = true,
})

-- Ignore maximize requests from all apps.
hl.window_rule({
    name  = "suppress-maximize-events",
    match = { class = ".*" },
    suppress_event = "maximize",
})

-- Fix dragging issues in empty XWayland windows.
hl.window_rule({
    name  = "fix-xwayland-drags",
    match = {
        class      = "^$",
        title      = "^$",
        xwayland   = true,
        float      = true,
        fullscreen = false,
        pin        = false,
    },
    no_focus = true,
})

-- Layer animations (bar, logout dialog, wallpaper).
hl.layer_rule({ name = "waybar",        match = { namespace = "^waybar$" },        animation = "slide down" })
hl.layer_rule({ name = "logout-dialog", match = { namespace = "^logout_dialog$" }, animation = "slide top" })
hl.layer_rule({ name = "wallpaper",     match = { namespace = "^wallpaper$" },     animation = "fade 50%" })
