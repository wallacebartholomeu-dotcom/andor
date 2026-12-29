-- ANDOR — Core Keybindings (Milestone 1.2 base; Bridge Modes bound in 1.4)

local mod = "SUPER"

-- Core applications
hl.bind(mod .. " + Return",    hl.dsp.exec_cmd("foot"))
hl.bind(mod .. " + Space",     hl.dsp.exec_cmd("fuzzel"))
hl.bind(mod .. " + A",         hl.dsp.exec_cmd("sh -c 'gtk-launch antigravity-app >/dev/null 2>&1 || exec /opt/Antigravity/antigravity-app'"))
hl.bind(mod .. " + P",         hl.dsp.exec_cmd("sh -c 'gtk-launch pycharm-community_pycharm-community >/dev/null 2>&1 || exec /snap/bin/pycharm-community'"))
hl.bind(mod .. " + T",         hl.dsp.exec_cmd("gtk-launch sdds"))
hl.bind(mod .. " + R",         hl.dsp.exec_cmd("sh -c 'if [ -d \"$HOME/Dev/python/bobafett\" ]; then cd \"$HOME/Dev/python/bobafett\"; else cd \"$HOME/Dev/python/PycharmProjects/aidra\"; fi && exec .venv/bin/python main.py'"))
hl.bind(mod .. " + C",         hl.dsp.exec_cmd("google-chrome-stable"))
hl.bind(mod .. " + F",         hl.dsp.exec_cmd("firefox"))
hl.bind(mod .. " + E",         hl.dsp.exec_cmd("gnome-text-editor"))
hl.bind(mod .. " + N",         hl.dsp.exec_cmd("foot --app-id=foot-nmtui --window-size-chars=84x24 -e nmtui"))
hl.bind(mod .. " + SHIFT + N", hl.dsp.exec_cmd("andor-vpn"))
hl.bind(mod .. " + SHIFT + S", hl.dsp.exec_cmd("andor-ssh"))
hl.bind(mod .. " + SHIFT + H", hl.dsp.exec_cmd("andor-http-test"))
hl.bind(mod .. " + SHIFT + V", hl.dsp.exec_cmd("sh -c 'cliphist list | fuzzel --dmenu --prompt \"CLIP > \" | cliphist decode | wl-copy'"))

-- Window management
hl.bind(mod .. " + Q",         hl.dsp.window.close())
hl.bind(mod .. " + SHIFT + F", hl.dsp.window.fullscreen({ mode = 0 }))
hl.bind(mod .. " + M",         hl.dsp.window.fullscreen({ mode = 1 }))
hl.bind(mod .. " + V",         hl.dsp.window.float({ action = "toggle" }))
hl.bind(mod .. " + S",         hl.dsp.layout("togglesplit"))

-- Scratchpad (special workspace; physical key below Esc = code:49 on ABNT2 br & us)
hl.bind(mod .. " + code:49",         hl.dsp.workspace.toggle_special("scratchpad"))
hl.bind(mod .. " + SHIFT + code:49", hl.dsp.window.move({ workspace = "special:scratchpad" }))

-- Directional focus
hl.bind(mod .. " + left",  hl.dsp.focus({ direction = "left" }))
hl.bind(mod .. " + right", hl.dsp.focus({ direction = "right" }))
hl.bind(mod .. " + up",    hl.dsp.focus({ direction = "up" }))
hl.bind(mod .. " + down",  hl.dsp.focus({ direction = "down" }))

-- Directional swap
hl.bind(mod .. " + SHIFT + left",  hl.dsp.window.swap({ direction = "left" }))
hl.bind(mod .. " + SHIFT + right", hl.dsp.window.swap({ direction = "right" }))
hl.bind(mod .. " + SHIFT + up",    hl.dsp.window.swap({ direction = "up" }))
hl.bind(mod .. " + SHIFT + down",  hl.dsp.window.swap({ direction = "down" }))

-- Bridge Modes & HOLOTABLE LOCK (via andor-ctl -> andor-daemon)
hl.bind(mod .. " + F1", hl.dsp.exec_cmd("andor-ctl mode radar"))
hl.bind(mod .. " + F2", hl.dsp.exec_cmd("andor-ctl mode web"))
hl.bind(mod .. " + F3", hl.dsp.exec_cmd("andor-ctl mode intel"))
hl.bind(mod .. " + L",  hl.dsp.exec_cmd("andor-ctl lock toggle"))

-- Workspaces 1..9 (routed via andor-ctl to enforce HOLOTABLE LOCK; falls back to hyprctl if daemon is down)
for i = 1, 9 do
    hl.bind(mod .. " + " .. i,         hl.dsp.exec_cmd("andor-ctl ws " .. i))
    hl.bind(mod .. " + SHIFT + " .. i, hl.dsp.exec_cmd("andor-ctl move-ws " .. i))
end

-- Mouse move / resize
hl.bind(mod .. " + mouse:272", hl.dsp.window.drag(),   { mouse = true })
hl.bind(mod .. " + mouse:273", hl.dsp.window.resize(), { mouse = true })

-- Session controls
hl.bind("CTRL + ALT + L",      hl.dsp.exec_cmd("andor-lock"))
hl.bind(mod .. " + Escape",    hl.dsp.exec_cmd("andor-power"))
hl.bind(mod .. " + SHIFT + R", hl.dsp.exec_cmd("andor-reload"))
hl.bind(mod .. " + SHIFT + E", hl.dsp.exit())

-- Audio (PipeWire / WirePlumber via wpctl + mako OSD)
hl.bind("XF86AudioRaiseVolume", hl.dsp.exec_cmd("andor-osd vol-up"),   { locked = true, repeating = true })
hl.bind("XF86AudioLowerVolume", hl.dsp.exec_cmd("andor-osd vol-down"), { locked = true, repeating = true })
hl.bind("XF86AudioMute",        hl.dsp.exec_cmd("andor-osd vol-mute"), { locked = true })
hl.bind("XF86AudioMicMute",     hl.dsp.exec_cmd("andor-osd mic-mute"), { locked = true })

-- Display brightness (laptops with backlight via brightnessctl + mako OSD)
hl.bind("XF86MonBrightnessUp",   hl.dsp.exec_cmd("andor-osd bright-up"),   { locked = true, repeating = true })
hl.bind("XF86MonBrightnessDown", hl.dsp.exec_cmd("andor-osd bright-down"), { locked = true, repeating = true })

-- Screenshots (Wayland native grim + slurp -> wl-copy)
hl.bind("Print",         hl.dsp.exec_cmd("sh -c 'grim -g \"$(slurp)\" - | wl-copy'"))
hl.bind("SHIFT + Print", hl.dsp.exec_cmd("sh -c 'grim - | wl-copy'"))
