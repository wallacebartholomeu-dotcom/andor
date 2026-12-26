-- ANDOR — Hardware Profile: Generic Single-Screen Laptop (laptop-single)
-- No hardcoded resolution: adapts to the active internal panel via `preferred`.
-- Workspaces 1..9 remain free (no per-monitor rules); Bridge Modes anchor to WS 1/2/3.

hl.monitor({
    output = "eDP-1",
    mode = "preferred",
    position = "0x0",
    scale = 1,
})

-- Generic fallback for panels not named eDP-1 (e.g. eDP-2, LVDS-1) or temporary external outputs
hl.monitor({
    output = "",
    mode = "preferred",
    position = "auto",
    scale = 1,
})

-- Compact-screen layout tuning (e.g., 1366x768)
hl.config({
    general = {
        gaps_in = 2,
        gaps_out = 4,
    },
    binds = {
        hide_special_on_workspace_change = true,
    },
})

-- Scratchpad special workspace with on-demand foot terminal (Super+grave / Super+Shift+grave)
hl.workspace_rule({
    workspace = "special:scratchpad",
    gaps_in = 4,
    gaps_out = 18,
    on_created_empty = "foot --app-id=foot-scratchpad",
})

-- Auto-lock session when closing laptop lid
hl.bind("switch:on:Lid Switch", hl.dsp.exec_cmd("andor-lock"), { locked = true })

-- Route TARIS and AIDRA silently to RADAR OPS (WS 1); andor-daemon notifies via mako
hl.window_rule({
    name = "radar-ops-taris",
    match = { class = "^br\\.mil\\.decea\\.icea\\.python3$" },
    workspace = "1 silent",
})

hl.window_rule({
    name = "radar-ops-aidra",
    match = { class = "^chrome-127\\.0\\.0\\.1__-Default$" },
    workspace = "1 silent",
})
