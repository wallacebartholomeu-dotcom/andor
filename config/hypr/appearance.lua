-- ANDOR — Visual Identity (Andor / Rogue One) & Core Compositor Behavior

hl.config({
    general = {
        gaps_in = 4,
        gaps_out = 6,
        border_size = 2,
        col = {
            -- Default INTEL mode border (#06B6D4); updated dynamically by andor-daemon
            active_border = "rgba(06B6D4ff)",
            inactive_border = "rgba(263042ff)",
        },
        resize_on_border = false,
        allow_tearing = false,
        layout = "dwindle",
    },

    decoration = {
        rounding = 2,
        rounding_power = 2,
        active_opacity = 1.0,
        inactive_opacity = 1.0,
        shadow = {
            enabled = false,
        },
        blur = {
            enabled = false,
        },
    },

    animations = {
        enabled = true,
    },

    dwindle = {
        preserve_split = true,
    },

    misc = {
        force_default_wallpaper = 0,
        disable_hyprland_logo = true,
        disable_splash_rendering = true,
        disable_hyprland_guiutils_check = true,
        font_family = "JetBrains Mono",
        background_color = "0x0B0E14",
    },

    xwayland = {
        enabled = true,
        force_zero_scaling = true,
    },

    ecosystem = {
        no_update_news = true,
        no_donation_nag = true,
    },

    input = {
        kb_layout = "br,us",
        kb_variant = ",alt-intl",
        kb_options = "",
        follow_mouse = 1,
        sensitivity = 0,
        touchpad = {
            natural_scroll = false,
            tap_to_click = true,
        },
    },
})

-- Crisp, minimal animations (< 150ms feel, zero bounce)
hl.curve("andorQuick", { type = "bezier", points = { { 0.15, 0.0 }, { 0.1, 1.0 } } })
hl.curve("andorLinear", { type = "bezier", points = { { 0.0, 0.0 }, { 1.0, 1.0 } } })

hl.animation({ leaf = "global",     enabled = true,  speed = 3, bezier = "andorQuick" })
hl.animation({ leaf = "border",     enabled = true,  speed = 2, bezier = "andorLinear" })
hl.animation({ leaf = "windows",    enabled = true,  speed = 2, bezier = "andorQuick" })
hl.animation({ leaf = "fade",       enabled = true,  speed = 2, bezier = "andorLinear" })
hl.animation({ leaf = "workspaces", enabled = true,  speed = 2, bezier = "andorQuick", style = "fade" })
hl.animation({ leaf = "layers",     enabled = true,  speed = 2, bezier = "andorLinear", style = "fade" })
