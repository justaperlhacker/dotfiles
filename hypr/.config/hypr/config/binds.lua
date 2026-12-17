-- Keybinds: classic CachyOS layout translated to Hyprland's Lua config API.

local MOD = "SUPER"

local function resize_by(dx, dy)
    return hl.dsp.window.resize({ x = dx, y = dy, relative = true })
end

-- Applications and session -------------------------------------------------
hl.bind(MOD .. " + Return", hl.dsp.exec_cmd(TERMINAL))
hl.bind(MOD .. " + E",      hl.dsp.exec_cmd(FILE_MANAGER))
hl.bind(MOD .. " + Space",  hl.dsp.exec_cmd(LAUNCHER))
hl.bind(MOD .. " + Q",      hl.dsp.window.close())
hl.bind(MOD .. " + SHIFT + M", hl.dsp.exit())
hl.bind(MOD .. " + L",      hl.dsp.exec_cmd(LOCK))
hl.bind(MOD .. " + O",      hl.dsp.exec_cmd("pkill -SIGUSR2 -x waybar"))

-- Window management --------------------------------------------------------
hl.bind(MOD .. " + V",     hl.dsp.window.float({ action = "toggle" }))
hl.bind(MOD .. " + F",     hl.dsp.window.fullscreen())
hl.bind(MOD .. " + Y",     hl.dsp.window.pin({ action = "toggle" }))
hl.bind(MOD .. " + J",     hl.dsp.layout("togglesplit"))
hl.bind(MOD .. " + K",     hl.dsp.group.toggle())
hl.bind(MOD .. " + Tab",   hl.dsp.group.next())
hl.bind("ALT + Tab",       hl.dsp.window.cycle_next())
hl.bind(MOD .. " + mouse:272", hl.dsp.window.drag(),   { mouse = true })
hl.bind(MOD .. " + mouse:273", hl.dsp.window.resize(), { mouse = true })

-- Toggle gaps: reset to CachyOS defaults (out 5, in 3) or remove them.
hl.bind(MOD .. " + SHIFT + G", function()
    hl.config({ general = { gaps_out = 5, gaps_in = 3 } })
end)
hl.bind(MOD .. " + G", function()
    hl.config({ general = { gaps_out = 0, gaps_in = 0 } })
end)

-- Focus and move -----------------------------------------------------------
hl.bind(MOD .. " + left",       hl.dsp.focus({ direction = "left" }))
hl.bind(MOD .. " + right",      hl.dsp.focus({ direction = "right" }))
hl.bind(MOD .. " + up",         hl.dsp.focus({ direction = "up" }))
hl.bind(MOD .. " + down",       hl.dsp.focus({ direction = "down" }))
hl.bind(MOD .. " + SHIFT + left",  hl.dsp.window.move({ direction = "left" }))
hl.bind(MOD .. " + SHIFT + right", hl.dsp.window.move({ direction = "right" }))
hl.bind(MOD .. " + SHIFT + up",    hl.dsp.window.move({ direction = "up" }))
hl.bind(MOD .. " + SHIFT + down",  hl.dsp.window.move({ direction = "down" }))

-- Resize mode: SUPER+R, then arrows/hjkl, Escape exits.
hl.bind(MOD .. " + R", hl.dsp.submap("resize"))
hl.define_submap("resize", function()
    local steps = {
        { "right",  15,   0 },
        { "left",  -15,   0 },
        { "up",      0, -15 },
        { "down",    0,  15 },
        { "l",      15,   0 },
        { "h",     -15,   0 },
        { "k",       0, -15 },
        { "j",       0,  15 },
    }
    for _, step in ipairs(steps) do
        hl.bind(step[1], resize_by(step[2], step[3]))
    end
    hl.bind("escape", hl.dsp.submap("reset"))
end)

-- Quick resize without entering a submap.
hl.bind(MOD .. " + CTRL + SHIFT + right", resize_by( 15,   0))
hl.bind(MOD .. " + CTRL + SHIFT + left",  resize_by(-15,   0))
hl.bind(MOD .. " + CTRL + SHIFT + up",    resize_by(  0, -15))
hl.bind(MOD .. " + CTRL + SHIFT + down",  resize_by(  0,  15))
hl.bind(MOD .. " + CTRL + SHIFT + l",     resize_by( 15,   0))
hl.bind(MOD .. " + CTRL + SHIFT + h",     resize_by(-15,   0))
hl.bind(MOD .. " + CTRL + SHIFT + k",     resize_by(  0, -15))
hl.bind(MOD .. " + CTRL + SHIFT + j",     resize_by(  0,  15))

-- Workspaces ----------------------------------------------------------------
-- SUPER+N switches, SUPER+CTRL+N moves a window and follows,
-- SUPER+SHIFT+N moves it silently. 10 maps to key 0.
for i = 1, 10 do
    local key = i % 10
    hl.bind(MOD .. " + " .. key,         hl.dsp.focus({ workspace = i }))
    hl.bind(MOD .. " + CTRL + " .. key,  hl.dsp.window.move({ workspace = i }))
    hl.bind(MOD .. " + SHIFT + " .. key, hl.dsp.window.move({ workspace = i, follow = false }))
end

hl.bind(MOD .. " + CTRL + left",  hl.dsp.window.move({ workspace = "e-1" }))
hl.bind(MOD .. " + CTRL + right", hl.dsp.window.move({ workspace = "e+1" }))
hl.bind(MOD .. " + period",       hl.dsp.focus({ workspace = "e+1" }))
hl.bind(MOD .. " + comma",        hl.dsp.focus({ workspace = "e-1" }))
hl.bind(MOD .. " + slash",        hl.dsp.focus({ workspace = "previous" }))
hl.bind(MOD .. " + mouse_down",   hl.dsp.focus({ workspace = "e+1" }))
hl.bind(MOD .. " + mouse_up",     hl.dsp.focus({ workspace = "e-1" }))

-- Scratchpad: SUPER+S toggles the special workspace, SUPER+SHIFT+S sends the
-- active window there.
hl.bind(MOD .. " + S",         hl.dsp.workspace.toggle_special())
hl.bind(MOD .. " + SHIFT + S", hl.dsp.window.move({ workspace = "special" }))

-- Screenshots: copy to clipboard, save to Pictures and notify via mako.
hl.bind("Print",       hl.dsp.exec_cmd(SCREENSHOT .. " area"))
hl.bind("CTRL + Print", hl.dsp.exec_cmd(SCREENSHOT .. " active"))
hl.bind("ALT + Print",  hl.dsp.exec_cmd(SCREENSHOT .. " screen"))

-- Hardware keys -------------------------------------------------------------
hl.bind("XF86AudioRaiseVolume", hl.dsp.exec_cmd("$HOME/.config/hypr/scripts/volume up"),   { locked = true, repeating = true })
hl.bind("XF86AudioLowerVolume", hl.dsp.exec_cmd("$HOME/.config/hypr/scripts/volume down"), { locked = true, repeating = true })
hl.bind("XF86AudioMute",        hl.dsp.exec_cmd("$HOME/.config/hypr/scripts/volume mute"), { locked = true })
hl.bind("XF86AudioMicMute",     hl.dsp.exec_cmd("wpctl set-mute @DEFAULT_AUDIO_SOURCE@ toggle"), { locked = true })

hl.bind("XF86AudioPlay",  hl.dsp.exec_cmd("playerctl play-pause"), { locked = true })
hl.bind("XF86AudioPause", hl.dsp.exec_cmd("playerctl play-pause"), { locked = true })
hl.bind("XF86AudioNext",  hl.dsp.exec_cmd("playerctl next"),       { locked = true })
hl.bind("XF86AudioPrev",  hl.dsp.exec_cmd("playerctl previous"),   { locked = true })

hl.bind("XF86MonBrightnessUp",   hl.dsp.exec_cmd("brightnessctl -e4 -n2 set 5%+"), { locked = true, repeating = true })
hl.bind("XF86MonBrightnessDown", hl.dsp.exec_cmd("brightnessctl -e4 -n2 set 5%-"), { locked = true, repeating = true })
