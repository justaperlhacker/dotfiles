-- Session startup for the standalone Hyprland + Waybar stack.

hl.on("hyprland.start", function()
    -- Push the session environment to systemd/D-Bus-activated services.
    hl.exec_cmd("dbus-update-activation-environment --systemd --all")

    -- Wallpaper, bar, notifications, tray applets, volume OSD and polkit.
    hl.exec_cmd("swaybg -o '*' -i /usr/share/wallpapers/cachyos-wallpapers/Skyscraper.png -m fill")
    hl.exec_cmd("waybar")
    hl.exec_cmd("mako")
    hl.exec_cmd("nm-applet --indicator")
    hl.exec_cmd("blueman-applet")
    hl.exec_cmd("$HOME/.config/hypr/scripts/wob-start")
    hl.exec_cmd("/usr/lib/polkit-kde-authentication-agent-1")

    -- Lock after 5 minutes idle and before sleeping.
    hl.exec_cmd(IDLE)

    -- KDE wallet support for KDE apps used in this session (SDDM PAM unlock).
    hl.exec_cmd("kwalletd6")
    hl.exec_cmd("/usr/lib/pam_kwallet_init")
end)
