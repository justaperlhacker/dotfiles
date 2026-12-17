-- Hyprland configuration: classic CachyOS stack, Lua config for Hyprland 0.57+.
--
-- Standalone session: Hyprland + Waybar + Wofi + Mako + Swaylock + Wlogout.
-- No DMS, Noctalia, or Niri integration is loaded here.
--
-- Modules live in config/ and load in order. Optional per-host overrides go in
-- ~/.config/hypr/local.lua (untracked; see local.lua.example).

require("config.colors")
require("config.defaults")
require("config.environment")
require("config.monitors")
require("config.inputs")
require("config.animations")
require("config.decorations")
require("config.variables")
require("config.windowrules")
require("config.binds")
require("config.autostart")

-- Only load local.lua when it exists, so syntax/runtime errors are not hidden.
if package.searchpath("local", package.path) then
    require("local")
end
