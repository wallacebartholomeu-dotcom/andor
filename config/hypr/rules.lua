-- ANDOR — Base Window & Layer Rules

hl.window_rule({
    name = "suppress-maximize-events",
    match = { class = ".*" },
    suppress_event = "maximize",
})

hl.window_rule({
    name = "fix-xwayland-drags",
    match = {
        class = "^$",
        title = "^$",
        xwayland = true,
        float = true,
        fullscreen = false,
        pin = false,
    },
    no_focus = true,
})

hl.window_rule({
    name = "float-pavucontrol",
    match = { class = "^(pavucontrol|org\\.pulseaudio\\.pavucontrol)$" },
    float = true,
    center = true,
})

hl.window_rule({
    name = "float-portal-dialogs",
    match = { class = "^xdg-desktop-portal-gtk$" },
    float = true,
    center = true,
})

hl.window_rule({
    name = "float-mate-polkit",
    match = { class = "^polkit-mate-authentication-agent-1$" },
    float = true,
    center = true,
})

hl.window_rule({
    name = "float-network-tools",
    match = { class = "^(foot-nmtui|nm-connection-editor)$" },
    float = true,
    center = true,
})
