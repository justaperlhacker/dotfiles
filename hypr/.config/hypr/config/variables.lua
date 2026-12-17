-- General behaviour, layout and window-group variables (CachyOS defaults).

hl.config({
    general = {
        gaps_in        = 3,
        gaps_out       = 5,
        border_size    = 3,
        resize_on_border = true,
        col = {
            active_border   = CACHYLGREEN,
            inactive_border = CACHYMBLUE,
        },
        layout = "dwindle",
        snap = {
            enabled = true,
        },
    },
    group = {
        col = {
            border_active          = CACHYDGREEN,
            border_inactive        = CACHYLGREEN,
            border_locked_active   = CACHYMGREEN,
            border_locked_inactive = CACHYDBLUE,
        },
        groupbar = {
            font_family = "Fira Sans",
            text_color  = CACHYDBLUE,
            col = {
                active          = CACHYDGREEN,
                inactive        = CACHYLGREEN,
                locked_active   = CACHYMGREEN,
                locked_inactive = CACHYDBLUE,
            },
        },
    },
    misc = {
        font_family          = "Fira Sans",
        splash_font_family   = "Fira Sans",
        disable_hyprland_logo = true,
        col = {
            splash = CACHYLGREEN,
        },
        background_color = CACHYDBLUE,
        enable_swallow   = true,
        swallow_regex    = "^(nautilus|nemo|thunar|dolphin|btrfs-assistant)$",
        focus_on_activate = true,
        vrr              = 2,
    },
    render = {
        direct_scanout = true,
    },
    dwindle = {
        special_scale_factor = 0.8,
        preserve_split       = true,
    },
    master = {
        new_status           = "master",
        special_scale_factor = 0.8,
    },
    binds = {
        allow_workspace_cycles           = true,
        workspace_back_and_forth         = true,
        workspace_center_on              = true,
        movefocus_cycles_fullscreen      = true,
        window_direction_monitor_fallback = true,
    },
    ecosystem = {
        no_update_news = true,
        no_donation_nag = true,
    },
})
