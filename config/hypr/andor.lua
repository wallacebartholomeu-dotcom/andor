-- ANDOR — Hyprland 0.57+ Entrypoint (Lua)
-- Loaded via: start-hyprland -- -c ~/.config/andor/hypr/andor.lua

local source = debug.getinfo(1, "S").source
local config_dir = source:match("^@(.*/)") or (os.getenv("HOME") .. "/.config/andor/hypr/")
package.path = config_dir .. "?.lua;" .. config_dir .. "?/init.lua;" .. package.path

-- Core Wayland / Session environment
hl.env("ANDOR_SESSION", "1")
hl.env("XDG_CURRENT_DESKTOP", "Hyprland")
hl.env("XDG_SESSION_TYPE", "wayland")
hl.env("XDG_SESSION_DESKTOP", "Hyprland")
hl.env("GDK_BACKEND", "wayland,x11,*")
hl.env("QT_QPA_PLATFORM", "wayland;xcb")
hl.env("SDL_VIDEODRIVER", "wayland")
hl.env("MOZ_ENABLE_WAYLAND", "1")
hl.env("ELECTRON_OZONE_PLATFORM_HINT", "auto")
hl.env("XCURSOR_SIZE", "24")
hl.env("HYPRCURSOR_SIZE", "24")

-- Clear Lua module cache so `hyprctl reload` always re-reads updated files
for _, modname in ipairs({
    "appearance",
    "keybinds",
    "rules",
    "profiles.laptop-dev",
    "profiles.laptop-single",
    "profiles.bridge-3mon",
}) do
    package.loaded[modname] = nil
end

-- Load modular configuration
require("appearance")
require("keybinds")
require("rules")

-- Load active hardware profile (~/.config/andor/profile; default: laptop-dev)
local function read_profile()
    local home = os.getenv("HOME") or ""
    local f = io.open(home .. "/.config/andor/profile", "r")
    if not f then
        return "laptop-dev"
    end
    local line = f:read("*l")
    f:close()
    if line then
        line = line:gsub("^%s+", ""):gsub("%s+$", "")
        if line ~= "" then
            return line
        end
    end
    return "laptop-dev"
end

local profile = read_profile()
local ok, err = pcall(require, "profiles." .. profile)
if not ok then
    require("profiles.laptop-dev")
end

-- Minimal deterministic session autostart (zero bloat)
hl.on("hyprland.start", function()
    hl.exec_cmd("dbus-update-activation-environment --systemd WAYLAND_DISPLAY XDG_CURRENT_DESKTOP XDG_SESSION_TYPE XDG_SESSION_DESKTOP ANDOR_SESSION")
    hl.exec_cmd("systemctl --user import-environment WAYLAND_DISPLAY XDG_CURRENT_DESKTOP XDG_SESSION_TYPE XDG_SESSION_DESKTOP ANDOR_SESSION")
    hl.exec_cmd("mako")
    hl.exec_cmd("/usr/libexec/polkit-mate-authentication-agent-1")
    hl.exec_cmd("wl-paste --type text --watch cliphist store")
    hl.exec_cmd("wl-paste --type image --watch cliphist store")
    hl.exec_cmd("sh -c 'andor-daemon & sleep 0.25 && andor-hud'")
end)
