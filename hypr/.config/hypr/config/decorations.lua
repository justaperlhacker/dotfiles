-- CachyOS decoration defaults: 4px rounding, no shadows, blurred xray.

hl.config({
    decoration = {
        active_opacity   = 1.0,
        inactive_opacity = 1.0,
        rounding         = 4,
        blur = {
            enabled = true,
            size    = 15,
            passes  = 2,
            xray    = true,
        },
        shadow = {
            enabled = false,
        },
    },
})
