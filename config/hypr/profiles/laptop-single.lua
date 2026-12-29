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

-- Scratchpad special workspace with on-demand foot terminal (Super+' / Super+Shift+')
hl.workspace_rule({
    workspace = "special:scratchpad",
    gaps_in = 4,
    gaps_out = 18,
})

hl.window_rule({
    name = "scratchpad-foot",
    match = { class = "^foot-scratchpad$" },
    workspace = "special:scratchpad",
})

if _G.__andor_scratchpad_sub then
    pcall(function() _G.__andor_scratchpad_sub:unsubscribe() end)
end
_G.__andor_scratchpad_sub = hl.on("workspace.created", function(ws)
    if ws and ws.is_empty and (ws.name == "special:scratchpad" or ws.addressable_name == "special:scratchpad") then
        hl.exec_cmd("foot --app-id=foot-scratchpad")
    end
end)

-- Auto-lock session when closing laptop lid
hl.bind("switch:on:Lid Switch", hl.dsp.exec_cmd("andor-lock"), { locked = true })

-- Route core apps silently to their dedicated Bridge Mode workspaces; andor-daemon notifies via mako
-- WS 1: RADAR OPS (TARIS, AIDRA)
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

-- WS 2: DEV FORGE (Google Antigravity, PyCharm)
hl.window_rule({
    name = "dev-forge-antigravity",
    match = { class = "^antigravity-app$" },
    workspace = "2 silent",
})

hl.window_rule({
    name = "dev-forge-pycharm",
    match = { class = "^jetbrains-pycharm$" },
    workspace = "2 silent",
})

-- WS 3: INTEL (Google Chrome, Firefox — does not collide with AIDRA chrome-127.0.0.1__-Default)
hl.window_rule({
    name = "intel-chrome",
    match = { class = "^google-chrome$" },
    workspace = "3 silent",
})

hl.window_rule({
    name = "intel-firefox",
    match = { class = "^(firefox_firefox|firefox)$" },
    workspace = "3 silent",
})
