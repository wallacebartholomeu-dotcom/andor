"""Unit tests for Waybar JSON HUD formatters (including hidden CUPS when empty)."""

from __future__ import annotations

import json
from pathlib import Path
import unittest

from andor_daemon.hud import (
    format_hud_battery,
    format_hud_clock,
    format_hud_cups,
    format_hud_disk,
    format_hud_lock,
    format_hud_mode,
    format_hud_monitors,
    format_hud_net,
    format_hud_ssh,
    format_hud_sys,
    format_hud_vpn,
)


class TestHudFormatters(unittest.TestCase):
    def test_cups_hidden_when_queue_empty(self) -> None:
        empty = format_hud_cups({"cups": {"count": 0, "jobs": []}})
        self.assertEqual(empty["text"], "")
        self.assertEqual(empty["class"], "empty")

    def test_cups_visible_when_jobs_present(self) -> None:
        active = format_hud_cups({"cups": {"count": 2, "jobs": ["L365-1", "L365-2"]}})
        self.assertEqual(active["text"], "CUPS:2")
        self.assertEqual(active["class"], "active")
        self.assertIn("L365-1", active["tooltip"])

    def test_mode_and_lock_badges(self) -> None:
        st = {
            "mode": "radar",
            "mode_label": "RADAR OPS",
            "color_hex": "#D9383A",
            "holo_lock": True,
            "locked_holo_ws": 4,
            "roles": {"bridge": "DP-2", "holo": "DP-1", "data": "HDMI-A-1"},
            "workspaces": {"bridge": 1, "holo": 4, "data": 7},
            "multi_monitor": True,
        }
        mode = format_hud_mode(st)
        self.assertEqual(mode["class"], "mode-radar")
        self.assertEqual(mode["text"], "RADAR OPS")

        lock = format_hud_lock(st)
        self.assertEqual(lock["class"], "locked")
        self.assertEqual(lock["text"], "LOCK:4")

        mons = format_hud_monitors(st)
        self.assertEqual(mons["text"], "DAT:7  HOL:4  BRG:1")
        self.assertEqual(mons["class"], "multi")

    def test_sys_warn_and_clock(self) -> None:
        warn = format_hud_sys({"cpu_pct": 91.0, "mem": {"used_gb": 5.2, "total_gb": 7.5, "used_pct": 69.0}})
        self.assertEqual(warn["class"], "warn")
        self.assertEqual(warn["text"], "CPU 91%  RAM 5.2G 69%")
        clk = format_hud_clock({"clock": {"local": "10:40", "local_sec": "10:40:12", "zulu": "13:40Z", "date": "2026-12-02"}})
        self.assertEqual(clk["text"], "10:40 · 13:40Z")

    def test_single_monitor_hides_lock_and_dat_hol(self) -> None:
        st = {
            "mode": "web",
            "mode_label": "DEV FORGE",
            "color_hex": "#F59E0B",
            "holo_lock": False,
            "locked_holo_ws": 4,
            "roles": {"bridge": "eDP-1", "holo": None, "data": None},
            "workspaces": {"bridge": 2, "holo": None, "data": None},
            "multi_monitor": False,
        }
        mode = format_hud_mode(st)
        self.assertEqual(mode["text"], "DEV FORGE")
        self.assertEqual(mode["class"], "mode-web")
        self.assertNotIn("Holotable Lock", mode["tooltip"])

        lock = format_hud_lock(st)
        self.assertEqual(lock["text"], "")
        self.assertEqual(lock["class"], "hidden")

        mons = format_hud_monitors(st)
        self.assertEqual(mons["text"], "")
        self.assertEqual(mons["class"], "hidden")
        self.assertNotIn("DAT", mons["text"])
        self.assertNotIn("HOL", mons["text"])

    def test_waybar_config_contains_battery_bat0(self) -> None:
        cfg_path = Path(__file__).resolve().parents[2] / "config" / "waybar" / "config.jsonc"
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        self.assertIn("custom/battery", cfg["modules-right"])
        self.assertEqual(cfg["custom/battery"]["exec"], "andor-ctl hud battery")

        bat_missing = format_hud_battery({"battery": {"present": False}})
        self.assertEqual(bat_missing["text"], "")
        self.assertEqual(bat_missing["class"], "empty")

        bat_crit = format_hud_battery({
            "battery": {
                "present": True,
                "status": "Discharging",
                "capacity": 22,
                "critical_threshold_pct": 24,
                "warning_threshold_pct": 31,
                "voltage_v": 11.1,
                "power_w": 9.5,
                "health_pct": 76.5,
                "last_cutoff_pct": 16,
            }
        })
        self.assertEqual(bat_crit["text"], "BAT 22%")
        self.assertEqual(bat_crit["class"], "critical")
        self.assertIn("<= 24%", bat_crit["tooltip"])
        self.assertIn("16%", bat_crit["tooltip"])

        bat_chg = format_hud_battery({"battery": {"present": True, "status": "Charging", "capacity": 18, "critical_threshold_pct": 24}})
        self.assertEqual(bat_chg["text"], "BAT+18%")
        self.assertEqual(bat_chg["class"], "charging")

        self.assertIn("custom/disk", cfg["modules-right"])
        self.assertIn("nmtui", cfg["custom/net"]["on-click"])
        net_hud = format_hud_net({"net": {"rx_fmt": "1K", "tx_fmt": "2K", "rx_bps": 1024, "tx_bps": 2048}})
        self.assertIn("nmtui", net_hud["tooltip"])

        dsk_ok = format_hud_disk({
            "disk": {
                "mount": "/",
                "used_gb": 60.2,
                "avail_gb": 49.7,
                "total_gb": 115.8,
                "used_pct": 54.8,
                "io_pct": 12.4,
                "read_fmt": "1.0M",
                "write_fmt": "512K",
            }
        })
        self.assertEqual(dsk_ok["text"], "DSK 60/116G 12%")
        self.assertEqual(dsk_ok["class"], "normal")
        self.assertIn("Busy:  12.4%", dsk_ok["tooltip"])

        dsk_warn = format_hud_disk({"disk": {"mount": "/", "used_gb": 60.0, "avail_gb": 50.0, "total_gb": 115.8, "used_pct": 54.0, "io_pct": 92.0}})
        self.assertEqual(dsk_warn["class"], "warn")

        self.assertIn("custom/vpn", cfg["modules-right"])
        vpn_off = format_hud_vpn({"vpn": {"active": False, "names": []}})
        self.assertEqual(vpn_off["text"], "")
        self.assertEqual(vpn_off["class"], "empty")

        vpn_on = format_hud_vpn({"vpn": {"active": True, "names": ["VPN_CORPORATIVA"]}})
        self.assertEqual(vpn_on["class"], "active")
        self.assertTrue(vpn_on["text"].startswith("VPN:"))
        self.assertIn("VPN_CORPORATIVA", vpn_on["tooltip"])

        self.assertIn("custom/ssh", cfg["modules-right"])
        ssh_off = format_hud_ssh({"ssh": {"active": False, "port": 22, "ips": []}})
        self.assertEqual(ssh_off["text"], "")
        self.assertEqual(ssh_off["class"], "empty")

        ssh_on = format_hud_ssh({"ssh": {"active": True, "port": 22, "ips": ["192.168.1.50"]}})
        self.assertEqual(ssh_on["text"], "SSH")
        self.assertEqual(ssh_on["class"], "active")
        self.assertIn("192.168.1.50", ssh_on["tooltip"])


if __name__ == "__main__":
    unittest.main()
