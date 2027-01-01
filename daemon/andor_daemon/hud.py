"""Waybar custom-module JSON formatters for andor-hud."""

from __future__ import annotations

from typing import Any


NEXT_MODE: dict[str, str] = {
    "radar": "web",
    "web": "intel",
    "intel": "radar",
}


def format_hud_mode(status: dict[str, Any]) -> dict[str, str]:
    mode = str(status.get("mode", "intel"))
    label = str(status.get("mode_label", "INTEL"))
    color = str(status.get("color_hex", "#06B6D4"))
    hint = (
        "Click: cycle mode | Right-click: toggle Holotable Lock"
        if status.get("multi_monitor")
        else "Click: cycle mode"
    )
    return {
        "text": label,
        "class": f"mode-{mode}",
        "tooltip": f"Active Bridge Mode: {label} ({color})\n{hint}",
    }


def format_hud_lock(status: dict[str, Any]) -> dict[str, str]:
    if not status.get("multi_monitor"):
        return {"text": "", "class": "hidden", "tooltip": ""}

    locked = bool(status.get("holo_lock", False))
    ws = status.get("locked_holo_ws", 4)
    if locked:
        return {
            "text": f"LOCK:{ws}",
            "class": "locked",
            "tooltip": f"HOLOTABLE LOCKED on WS {ws} (Super+L to unlock)",
        }
    return {
        "text": "HOLO:FREE",
        "class": "unlocked",
        "tooltip": "Holotable unlocked (Super+L to lock)",
    }


def format_hud_monitors(status: dict[str, Any]) -> dict[str, str]:
    if not status.get("multi_monitor"):
        return {"text": "", "class": "hidden", "tooltip": ""}

    roles = status.get("roles") or {}
    ws = status.get("workspaces") or {}

    def _slot(tag: str, role_key: str) -> str:
        mon = roles.get(role_key)
        if not mon:
            return f"{tag}:--"
        val = ws.get(role_key)
        return f"{tag}:{val if val is not None else '?'}"

    text = f"{_slot('DAT', 'data')}  {_slot('HOL', 'holo')}  {_slot('BRG', 'bridge')}"
    tooltip_lines = [
        f"DATAPAD:        {roles.get('data') or 'disconnected'} (WS {ws.get('data')})",
        f"HOLOTABLE:      {roles.get('holo') or 'disconnected'} (WS {ws.get('holo')})",
        f"BRIDGE CONSOLE: {roles.get('bridge') or 'disconnected'} (WS {ws.get('bridge')})",
    ]
    return {
        "text": text,
        "class": "multi",
        "tooltip": "\n".join(tooltip_lines),
    }


def format_hud_net(telemetry: dict[str, Any]) -> dict[str, str]:
    net = telemetry.get("net") or {}
    rx = net.get("rx_fmt", "0B")
    tx = net.get("tx_fmt", "0B")
    return {
        "text": f"RX {rx}  TX {tx}",
        "class": "net",
        "tooltip": (
            f"Download: {net.get('rx_bps', 0)} B/s\n"
            f"Upload:   {net.get('tx_bps', 0)} B/s\n"
            "Click: Wi-Fi / Network (nmtui) | Right-click: nm-connection-editor"
        ),
    }


def format_hud_sys(telemetry: dict[str, Any]) -> dict[str, str]:
    cpu = float(telemetry.get("cpu_pct", 0.0))
    mem = telemetry.get("mem") or {}
    used_gb = float(mem.get("used_gb", 0.0))
    total_gb = float(mem.get("total_gb", 0.0))
    used_pct = float(mem.get("used_pct", 0.0))
    cls = "warn" if (cpu >= 85.0 or used_pct >= 85.0) else "normal"
    return {
        "text": f"CPU {cpu:.0f}%  RAM {used_gb:.1f}G {used_pct:.0f}%",
        "class": cls,
        "tooltip": f"CPU: {cpu:.1f}%\nRAM: {used_gb:.2f} / {total_gb:.2f} GiB ({used_pct:.1f}%)",
    }


def format_hud_disk(telemetry: dict[str, Any]) -> dict[str, str]:
    disk = telemetry.get("disk") or {}
    mount = str(disk.get("mount", "/"))
    used_gb = float(disk.get("used_gb", 0.0))
    avail_gb = float(disk.get("avail_gb", 0.0))
    total_gb = float(disk.get("total_gb", 0.0))
    used_pct = float(disk.get("used_pct", 0.0))
    io_pct = float(disk.get("io_pct", 0.0))
    read_fmt = str(disk.get("read_fmt", "0B"))
    write_fmt = str(disk.get("write_fmt", "0B"))
    cls = "warn" if (used_pct >= 85.0 or io_pct >= 85.0) else "normal"
    return {
        "text": f"DSK {used_gb:.0f}/{total_gb:.0f}G {io_pct:.0f}%",
        "class": cls,
        "tooltip": (
            f"Mount: {mount}\n"
            f"Used:  {used_gb:.1f} / {total_gb:.1f} GiB ({used_pct:.1f}%)\n"
            f"Avail: {avail_gb:.1f} GiB\n"
            f"Busy:  {io_pct:.1f}%  (R {read_fmt}/s  W {write_fmt}/s)"
        ),
    }


def format_hud_vpn(telemetry: dict[str, Any]) -> dict[str, str]:
    vpn = telemetry.get("vpn") or {}
    names = [str(n) for n in (vpn.get("names") or []) if str(n)]
    if not vpn.get("active") or not names:
        return {"text": "", "class": "empty", "tooltip": ""}
    short = names[0] if len(names[0]) <= 12 else names[0][:11] + "…"
    return {
        "text": f"VPN:{short}",
        "class": "active",
        "tooltip": "Active VPN:\n" + "\n".join(names) + "\nClick: toggle VPN (Super+Shift+N)",
    }


def format_hud_ssh(telemetry: dict[str, Any]) -> dict[str, str]:
    ssh = telemetry.get("ssh") or {}
    if not ssh.get("active"):
        return {"text": "", "class": "empty", "tooltip": ""}
    port = int(ssh.get("port", 22))
    ips = [str(ip) for ip in (ssh.get("ips") or []) if str(ip)]
    ip_lines = "\n".join(f"  {ip}" for ip in ips[:6]) if ips else "  (sem IP ativo)"
    return {
        "text": "SSH",
        "class": "active",
        "tooltip": f"SSH ativo (porta {port}):\n{ip_lines}\nClick: controlar SSH (Super+Shift+S)",
    }


def format_hud_battery(telemetry: dict[str, Any]) -> dict[str, str]:
    bat = telemetry.get("battery") or {}
    if not bat.get("present"):
        return {"text": "", "class": "empty", "tooltip": ""}

    cap = int(bat.get("capacity", 0))
    status = str(bat.get("status", "Unknown"))
    status_low = status.lower()
    crit = int(bat.get("critical_threshold_pct", 20))
    warn = int(bat.get("warning_threshold_pct", crit + 7))
    volt = float(bat.get("voltage_v", 0.0))
    power = float(bat.get("power_w", 0.0))
    health = float(bat.get("health_pct", 0.0))
    last_cutoff = bat.get("last_cutoff_pct")

    if status_low == "charging":
        text = f"BAT+{cap}%"
        cls = "charging"
    elif status_low in ("not charging", "full"):
        text = f"AC {cap}%"
        cls = "plugged"
    else:
        text = f"BAT {cap}%"
        if cap <= crit:
            cls = "critical"
        elif cap <= warn:
            cls = "warning"
        else:
            cls = "normal"

    lines = [
        f"Status:  {status} ({cap}%)",
        f"Power:   {power:.1f}W  |  {volt:.2f}V",
        f"Health:  {health:.1f}%",
        f"Alert:   vermelho <= {crit}% (adaptativo)",
    ]
    if last_cutoff is not None:
        lines.append(f"Último corte abrupto: {last_cutoff}%")

    return {
        "text": text,
        "class": cls,
        "tooltip": "\n".join(lines),
    }


def format_hud_cups(telemetry: dict[str, Any]) -> dict[str, str]:
    cups = telemetry.get("cups") or {}
    count = int(cups.get("count", 0))
    jobs = cups.get("jobs") or []
    if count <= 0:
        return {"text": "", "class": "empty", "tooltip": ""}
    return {
        "text": f"CUPS:{count}",
        "class": "active",
        "tooltip": "Active print queue:\n" + "\n".join(str(j) for j in jobs[:8]),
    }


def format_hud_clock(telemetry: dict[str, Any]) -> dict[str, str]:
    clk = telemetry.get("clock") or {}
    local_hm = clk.get("local", "--:--")
    zulu_hm = clk.get("zulu", "--:--Z")
    return {
        "text": f"{local_hm} · {zulu_hm}",
        "class": "clock",
        "tooltip": f"Date:  {clk.get('date', '')}\nLocal: {clk.get('local_sec', local_hm)}\nUTC:   {zulu_hm}",
    }
