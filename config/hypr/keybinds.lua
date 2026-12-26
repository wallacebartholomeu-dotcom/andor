-- ANDOR — Core Keybindings (Milestone 1.2 base; Bridge Modes bound in 1.4)

local mod = "SUPER"

-- Core applications
hl.bind(mod .. " + Return",    hl.dsp.exec_cmd("foot"))
hl.bind(mod .. " + Space",     hl.dsp.exec_cmd("fuzzel"))
hl.bind(mod .. " + SHIFT + V", hl.dsp.exec_cmd("sh -c 'cliphist list | fuzzel --dmenu --prompt \"CLIP > \" | cliphist decode | wl-copy'"))

-- Window management
hl.bind(mod .. " + Q", hl.dsp.window.close())
hl.bind(mod .. " + F", hl.dsp.window.fullscreen({ mode = 0 }))
hl.bind(mod .. " + M", hl.dsp.window.fullscreen({ mode = 1 }))
hl.bind(mod .. " + V", hl.dsp.window.float({ action = "toggle" }))
hl.bind(mod .. " + S", hl.dsp.layout("togglesplit"))

-- Scratchpad (special workspace; spawns foot on demand in laptop-single)
hl.bind(mod .. " + grave",         hl.dsp.workspace.toggle_special("scratchpad"))
hl.bind(mod .. " + SHIFT + grave", hl.dsp.window.move({ workspace = "special:scratchpad" }))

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
hl.bind(mod .. " + T",  hl.dsp.exec_cmd("andor-ctl lock toggle"))

-- Workspaces 1..9 (routed via andor-ctl to enforce HOLOTABLE LOCK; falls back to hyprctl if daemon is down)
for i = 1, 9 do
    hl.bind(mod .. " + " .. i,         hl.dsp.exec_cmd("andor-ctl ws " .. i))
    hl.bind(mod .. " + SHIFT + " .. i, hl.dsp.exec_cmd("andor-ctl move-ws " .. i))
end

-- Mouse move / resize
hl.bind(mod .. " + mouse:272", hl.dsp.window.drag(),   { mouse = true })
hl.bind(mod .. " + mouse:273", hl.dsp.window.resize(), { mouse = true })

-- Session controls
hl.bind(mod .. " + SHIFT + R", hl.dsp.exec_cmd("andor-reload"))
hl.bind(mod .. " + SHIFT + E", hl.dsp.exit())

-- Audio (PipeWire / WirePlumber via wpctl)
hl.bind("XF86AudioRaiseVolume", hl.dsp.exec_cmd("wpctl set-volume -l 1 @DEFAULT_AUDIO_SINK@ 5%+"), { locked = true, repeating = true })
hl.bind("XF86AudioLowerVolume", hl.dsp.exec_cmd("wpctl set-volume @DEFAULT_AUDIO_SINK@ 5%-"),      { locked = true, repeating = true })
hl.bind("XF86AudioMute",        hl.dsp.exec_cmd("wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle"),     { locked = true })
hl.bind("XF86AudioMicMute",     hl.dsp.exec_cmd("wpctl set-mute @DEFAULT_AUDIO_SOURCE@ toggle"),   { locked = true })

-- Display brightness (laptops with backlight via brightnessctl)
hl.bind("XF86MonBrightnessUp",   hl.dsp.exec_cmd("brightnessctl -e4 -n2 set 5%+"), { locked = true, repeating = true })
hl.bind("XF86MonBrightnessDown", hl.dsp.exec_cmd("brightnessctl -e4 -n2 set 5%-"), { locked = true, repeating = true })

-- Screenshots (Wayland native grim + slurp -> wl-copy)
hl.bind("Print",         hl.dsp.exec_cmd("sh -c 'grim -g \"$(slurp)\" - | wl-copy'"))
hl.bind("SHIFT + Print", hl.dsp.exec_cmd("sh -c 'grim - | wl-copy'"))
