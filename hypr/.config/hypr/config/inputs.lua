-- Input devices. Keyboard remaps match the other sessions on this machine:
-- Caps Lock emits Control_L, right Alt emits Super_L (custom:ralt_super).

hl.config({
    input = {
        kb_layout          = "us",
        kb_options         = "caps:ctrl_modifier,custom:ralt_super",
        numlock_by_default = true,
        repeat_delay       = 300,
        repeat_rate        = 50,
        follow_mouse       = 2,
        float_switch_override_focus = 2,
        sensitivity        = 0,
        touchpad = {
            natural_scroll       = true,
            tap_to_click         = true,
            disable_while_typing = true,
        },
    },
})

-- CachyOS touchpad gestures.
hl.gesture({ fingers = 4, direction = "horizontal", action = "workspace" })
hl.gesture({ fingers = 3, direction = "down",       action = "close" })
hl.gesture({ fingers = 3, direction = "up",         action = "fullscreen" })
hl.gesture({ fingers = 3, direction = "left",       action = "float" })
