-- Session startup for the standalone Hyprland + Waybar stack.
--
-- All ordering-sensitive startup (session environment export, PAM KWallet
-- unlock, KDE services and the desktop stack) lives in
-- scripts/hyprland-autostart.sh, mirroring niri-autostart.sh.
-- Startup log: ~/.local/state/hypr/autostart.log

hl.on("hyprland.start", function()
    hl.exec_cmd("$HOME/.config/hypr/scripts/hyprland-autostart.sh")
end)
